// The 01 launcher has a separate port from the stock FlowHMR desktop.
const fs = require('node:fs');
const path = require('node:path');
const lab = path.resolve(__dirname, '../..');

function desktopCheck(section, previous) {
  const marker = path.join(lab, 'FlowHMR/.cache/flowlab-port.txt');
  if (!fs.existsSync(marker)) throw Error('请先启动 01_FlowHMR.cmd');
  const port = Number(fs.readFileSync(marker, 'utf8').trim());
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('FlowLab 端口无效');
  const output = process.env.FLOWLAB_CHECK_DIR;
  const report = output ? path.resolve(output, section) : previous;
  fs.mkdirSync(report, {recursive: true});
  return {lab, origin: 'http://127.0.0.1:' + port, report};
}

module.exports = desktopCheck;
