// Business Rule on sn_customerservice_case. When: async, on update.
// Condition: current.state.changes() && !current.correlation_id.nil()
(function executeRule(current) {
    new HandoffWebhook().send(current.getValue('number'), current.getValue('state'), current.getValue('sys_updated_on'));
})(current);
