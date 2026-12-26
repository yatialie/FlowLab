"""Synthetic regression only. Nothing here is game evidence or written to a run folder."""
import unittest

from s3_play import N, FPS, Rotation, compare, controls, dock_target, np


MARK = dict(touch=7, grip=13, lift=25, apex=58, land=132, release=144, withdraw=151)


def fixture():
    # Independent specification of two continuous cycles followed by a manual reset.
    control, offset = [], []

    def emit(at, state, key="-", paused=0, shift=0):
        control.append(dict(frame=len(control), source_frame=at, mode=state, take=0, key=key,
                            paused=paused, view=0, active=int(13 <= at < 144), cup_target_error_mm=0,
                            phase=0 if at < 13 else 2 if at < 144 else 4, angle_error_deg=0))
        offset.append(shift)

    emit(0, "READY")
    for cycle, hold in enumerate((121, 7)):
        for at in range(58):
            emit(at, "LIFT", "E" if at == 0 else "E_ignored" if at == 5 else
                 "SpaceBar" if at == 42 else "-", shift=cycle)
            if at == 41:
                emit(at, "LIFT", "SpaceBar", paused=1, shift=cycle)
                emit(at, "LIFT", "E_ignored", paused=1, shift=cycle)
        for _ in range(hold):
            emit(58, "HOLD", shift=cycle)
        for at in range(59, N):
            emit(at, "PUT DOWN" if at < N-1 else "REST",
                 "E" if at == 59 else "E_ignored" if at == 65 else "-", shift=cycle)
        emit(N-1, "REST", shift=cycle)
    emit(0, "READY", "R")
    return control, np.array(offset)


def transforms(control, offset):
    def fields(n, names):
        return np.zeros(n, [(k, float) for k in names.split()])

    motion = fields(N, "frame sensor_frame depth_state valid phase grip dx dy dz qx qy qz qw")
    motion["sensor_frame"] = motion["frame"] = np.arange(N)
    motion["valid"] = motion["qw"] = 1
    motion["phase"][13:144] = 2
    motion["phase"][144:] = 4
    motion["grip"][13:144] = 1
    motion["dz"] = np.interp(np.arange(N), [24, 58, 132], [0, 8, 0])
    motion["dx"] = np.interp(np.arange(N), [24, 132], [0, 1])
    rt = fields(len(control), "sensor valid slot depth attached phase grip paused view clock_s progress "
                "cx cy cz cqx cqy cqz cqw wx wy wz wqx wqy wqz wqw relx rely relz relqx relqy relqz relqw")
    pick = np.array([row["source_frame"] for row in control])
    rt["clock_s"] = np.arange(len(rt))/FPS
    rt["progress"] = pick/FPS
    rt["sensor"] = pick
    rt["valid"] = rt["cqw"] = 1
    rt["paused"] = [r["paused"] for r in control]
    rt["phase"] = motion["phase"][pick]
    rt["attached"] = rt["grip"] = motion["grip"][pick]
    rt["cx"], rt["cz"] = motion["dx"][pick]+offset, motion["dz"][pick]
    rz = Rotation.from_euler("z", 90, degrees=True)
    p = np.zeros((N, 66, 3))
    p[:, :, 0] = np.arange(66)+3
    q = np.broadcast_to(rz.as_matrix(), (N, 66, 3, 3))
    rt["wx"], rt["wz"], rt["rely"] = rt["cx"]+3, rt["cz"], 3
    rt["wqz"], rt["wqw"] = rz.as_quat()[2:]
    rt["relqz"], rt["relqw"] = rz.inv().as_quat()[2:]
    world = np.zeros((len(rt), 66, 7))
    world[:, :, :3] = p[pick] + np.stack([rt["cx"], rt["cy"], rt["cz"]], axis=-1)[:, None, :]
    world[:, :, 3:] = rz.as_quat()
    return motion, [(p, q)]*4, rt, world


class PlayAuditTests(unittest.TestCase):
    def setUp(self):
        self.control, self.offset = fixture()

    def test_hold_pause_repeat_landing(self):
        info, _ = controls(self.control, MARK)
        self.assertEqual([c["activeHold"] for c in info["cycles"]], [121, 7])
        self.assertEqual(len(info["directRepeatShots"]), 1)
        self.assertIn("持杯切视角", info["notTested"])
        details, _ = compare(*transforms(self.control, self.offset), self.control, info)
        self.assertEqual(details["maxRepeatStepMm"], 0)
        self.assertEqual(details["cupStepWhilePausedMm"]["max"], 0)
        self.assertEqual(info["cycles"][0]["endFromStartMm"], 10)

    def test_replay_or_wrong_key_state(self):
        for mode, field, value in (("HOLD", "mode", "REPLAY"), ("HOLD", "source_frame", 59),
                                   ("LIFT", "take", 1), ("PUT DOWN", "key", "E")):
            control, _ = fixture()
            index = [i for i, r in enumerate(control) if r["mode"] == mode][2]
            control[index][field] = value
            with self.assertRaises(ValueError):
                controls(control, MARK)
        next(r for r in self.control if r["paused"] and r["key"] == "E_ignored")["key"] = "E"
        with self.assertRaises(ValueError):
            controls(self.control, MARK)

    def test_partial_cycle_not_counted(self):
        info, _ = controls(self.control[:-16], MARK)
        self.assertEqual(len(info["cycles"]), 1)
        self.assertTrue(info["partialCycle"])
        self.assertIn("直接重复整轮", info["notTested"])

    def test_reject_bone_swap_and_silent_reset(self):
        info, _ = controls(self.control, MARK)
        m, clips, rt, bones = transforms(self.control, self.offset)
        bones[150, 5, 1] += .3
        with self.assertRaises(ValueError):
            compare(m, clips, rt, bones, self.control, info)
        with self.assertRaises(ValueError):
            compare(*transforms(self.control, self.offset * 0), self.control, info)

    def test_dock_rejects_snap_and_far_target(self):
        m, *_ = transforms(self.control, self.offset)
        sample = np.arange(N)
        take = np.zeros(N, dtype=int)
        dock = np.zeros(N, [(k, float) for k in
                            "source_frame eligible weight dx_mm dy_mm target_x_cm target_y_cm".split()])
        dock["source_frame"], dock["eligible"] = sample, 1
        t = np.clip((sample-58)/(132-58), 0., 1.)
        dock["weight"] = t**3*(10.+t*(6.*t-15.))
        dock["dx_mm"] = -10*dock["weight"]
        correction = dock_target(m, sample, take, MARK, dock)
        self.assertAlmostEqual(correction[95, 0], -.5)
        self.assertAlmostEqual(correction[-1, 0], -1.)
        dock["dx_mm"][59:132] = 0.
        with self.assertRaises(ValueError):
            dock_target(m, sample, take, MARK, dock)
        m["dx"][132:] = 1.1
        dock["dx_mm"] = -11*dock["weight"]
        with self.assertRaises(ValueError):
            dock_target(m, sample, take, MARK, dock)


if __name__ == "__main__":
    unittest.main(verbosity=2)
