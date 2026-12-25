/**
 * Tells the Handoff hub that opportunities were closed. Sends only the ID; the hub reads the record itself.
 * If this call fails, the hub's missed-deal check picks the deal up later, so there is no retry here.
 */
public with sharing class HandoffWebhook implements Queueable, Database.AllowsCallouts {
    private static final Integer MAX_CALLOUTS = 100;
    private final List<Id> opportunityIds;

    public HandoffWebhook(List<Id> opportunityIds) {
        this.opportunityIds = opportunityIds;
    }

    public void execute(QueueableContext context) {
        Handoff_Settings__c settings = Handoff_Settings__c.getOrgDefaults();
        List<Id> later = new List<Id>();
        for (Integer i = 0; i < opportunityIds.size(); i++) {
            if (i < MAX_CALLOUTS) {
                send(opportunityIds[i], settings);
            } else {
                later.add(opportunityIds[i]);
            }
        }
        if (!later.isEmpty() && !Test.isRunningTest()) {
            System.enqueueJob(new HandoffWebhook(later));
        }
    }

    private static void send(Id opportunityId, Handoff_Settings__c settings) {
        String body = JSON.serialize(new Map<String, String>{ 'opportunity_id' => opportunityId });
        String timestamp = String.valueOf(DateTime.now().getTime() / 1000);
        HttpRequest req = new HttpRequest();
        req.setEndpoint(settings.Webhook_Url__c);
        req.setMethod('POST');
        req.setTimeout(10000);
        req.setHeader('Content-Type', 'application/json');
        req.setHeader('X-Timestamp', timestamp);
        req.setHeader('X-Signature', sign(timestamp + '.' + body, settings.Webhook_Secret__c));
        req.setBody(body);
        try {
            HttpResponse res = new Http().send(req);
            if (res.getStatusCode() != 202) {
                System.debug(LoggingLevel.ERROR, 'Handoff returned ' + res.getStatusCode() + ' for ' + opportunityId);
            }
        } catch (System.CalloutException e) {
            System.debug(LoggingLevel.ERROR, 'Handoff not reached for ' + opportunityId + ': ' + e.getMessage());
        }
    }

    @TestVisible
    private static String sign(String text, String secret) {
        return EncodingUtil.convertToHex(Crypto.generateMac('HmacSHA256', Blob.valueOf(text), Blob.valueOf(secret)));
    }
}
