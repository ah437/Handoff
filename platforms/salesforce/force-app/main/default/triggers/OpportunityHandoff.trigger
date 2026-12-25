trigger OpportunityHandoff on Opportunity (after insert, after update) {
    List<Id> closed = new List<Id>();
    for (Opportunity o : Trigger.new) {
        Boolean wasClosed = Trigger.isUpdate && Trigger.oldMap.get(o.Id).StageName == 'Closed Won';
        if (o.StageName == 'Closed Won' && !wasClosed) {
            closed.add(o.Id);
        }
    }
    if (!closed.isEmpty()) {
        System.enqueueJob(new HandoffWebhook(closed));
    }
}
