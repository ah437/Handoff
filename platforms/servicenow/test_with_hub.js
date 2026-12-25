// Runs the Script Include in Node, with stand-ins for the ServiceNow classes, against a running local hub.
// This checks the message and signature. It does not prove the script works inside ServiceNow.
const crypto = require('crypto'), fs = require('fs'), path = require('path'), vm = require('vm'), { execFileSync } = require('child_process');
const HUB = process.env.HUB_URL || 'http://127.0.0.1:8000';
const props = { 'handoff.webhook.url': HUB + '/webhooks/servicedesk', 'handoff.webhook.secret': process.env.WEBHOOK_SECRET || 'sandbox-webhook-secret' };
const world = {
    Class: { create: () => function () { this.initialize(); } }, Date, Math, JSON, String,
    gs: { getProperty: k => props[k], error: m => console.error(m) },
    GlideStringUtil: { base64Encode: s => Buffer.from(s).toString('base64') },
    GlideCertificateEncryption: function () { this.generateMac = (key, alg, text) => crypto.createHmac('sha256', Buffer.from(key, 'base64')).update(text).digest('base64'); },
    sn_ws: { RESTMessageV2: function () {
        const h = []; let url, body;
        this.setEndpoint = u => { url = u; }; this.setHttpMethod = () => {}; this.setRequestHeader = (k, v) => h.push('-H', `${k}: ${v}`); this.setRequestBody = b => { body = b; };
        this.execute = () => { const code = Number(execFileSync('curl', ['-s', '-o', '/dev/null', '-w', '%{http_code}', ...h, '--data-binary', body, url]).toString()); return { getStatusCode: () => code }; };
    } } };
vm.createContext(world);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'HandoffWebhook.js'), 'utf8'), world);
const status = vm.runInContext("new HandoffWebhook().send('CS0009999', '10', '2027-01-11 14:05:00')", world);
console.log('Hub returned', status);
process.exit(status === 202 ? 0 : 1);
