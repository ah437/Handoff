@IsTest
private class HandoffWebhookTest {
    private class HubMock implements HttpCalloutMock {
        public List<HttpRequest> requests = new List<HttpRequest>();
        public HttpResponse respond(HttpRequest req) {
            requests.add(req);
            HttpResponse res = new HttpResponse();
            res.setStatusCode(202);
            return res;
        }
    }

    @IsTest
    static void signatureMatchesTheHub() {
        // Expected value produced by hub/security.py for the same input.
        System.assertEquals('b8569b78799ff9e3cbff0fc2d63a33a2b57f3282abd07c37ae5e8e7d79a5f163', HandoffWebhook.sign('1700000000.{}', 'secret'));
    }

    @IsTest
    static void sendsOnceWhenADealCloses() {
        insert new Handoff_Settings__c(Webhook_Url__c = 'https://hub.example/webhooks/crm', Webhook_Secret__c = 'secret');
        Opportunity o = new Opportunity(Name = 'Test', StageName = 'Prospecting', CloseDate = Date.today());
        insert o;
        HubMock mock = new HubMock();
        Test.setMock(HttpCalloutMock.class, mock);
        Test.startTest();
        o.StageName = 'Closed Won';
        update o;
        Test.stopTest();
        System.assertEquals(1, mock.requests.size());
        System.assert(mock.requests[0].getBody().contains(o.Id));
    }
}
