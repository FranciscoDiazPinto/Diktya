// A preview belongs to the work queue only while it can still be reviewed.
export function isPendingPlan(plan) {
  return plan.status === 'preview' && (!plan.expires_at || Date.parse(plan.expires_at) > Date.now());
}
