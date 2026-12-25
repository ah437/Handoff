// Script Include: HandoffWebhook. Signs and sends a case change to the Handoff hub.
// Needs two system properties: handoff.webhook.url and handoff.webhook.secret (type: password2).
var HandoffWebhook = Class.create();
HandoffWebhook.prototype = {
    initialize: function () {},

    build: function (number, state, updatedOnUtc) {
        // GlideDateTime.getValue() is UTC in the form 2027-01-11 14:05:00
        return JSON.stringify({ case_number: number, state: state, updated_at: updatedOnUtc.replace(' ', 'T') + 'Z' });
    },

    sign: function (text, secret) {
        // Takes a base64 key and returns base64. The hub accepts hex or base64.
        return new GlideCertificateEncryption().generateMac(GlideStringUtil.base64Encode(secret), 'HmacSHA256', text);
    },

    send: function (number, state, updatedOnUtc) {
        var body = this.build(number, state, updatedOnUtc);
        var timestamp = String(Math.floor(new Date().getTime() / 1000));
        var request = new sn_ws.RESTMessageV2();
        request.setEndpoint(gs.getProperty('handoff.webhook.url'));
        request.setHttpMethod('POST');
        request.setRequestHeader('Content-Type', 'application/json');
        request.setRequestHeader('X-Timestamp', timestamp);
        request.setRequestHeader('X-Signature', this.sign(timestamp + '.' + body, gs.getProperty('handoff.webhook.secret')));
        request.setRequestBody(body);
        var status = request.execute().getStatusCode();
        if (status !== 202) {
            gs.error('Handoff returned ' + status + ' for case ' + number);
        }
        return status;
    },

    type: 'HandoffWebhook'
};
