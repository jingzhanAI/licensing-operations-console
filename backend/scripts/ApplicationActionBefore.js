/**
 * Runs BEFORE an application changes status. Any message returned blocks the change.
 *
 * ctx.action       workflow action, e.g. "recommend"
 * ctx.actor        username of the person acting
 * ctx.comment      text entered with the action
 * ctx.preview      true when the UI only asks "would this be allowed?"
 * ctx.application  { kind, feePaid, educationHours, requiredHours,
 *                    backgroundCheck, recommendedBy }
 */
function ApplicationActionBefore(ctx) {
  "use strict";
  var COMMENT_REQUIRED = ["request_info", "return_to_review", "deny", "withdraw"];
  var app = ctx.application;
  var messages = [];
  var commentRequired = COMMENT_REQUIRED.indexOf(ctx.action) !== -1;

  // Approval repeats the checks: the record is what counts, not the recommendation.
  if (ctx.action === "recommend" || ctx.action === "approve") {
    if (!app.feePaid) {
      messages.push("The application fee has not been recorded.");
    }
    if (app.educationHours < app.requiredHours) {
      messages.push(
        "Education hours are short: " + app.educationHours + " of " + app.requiredHours + "."
      );
    }
    if (app.backgroundCheck !== "CLEAR") {
      messages.push("The background check is not clear.");
    }
  }

  // Separation of duties.
  if (ctx.action === "approve" && app.recommendedBy === ctx.actor) {
    messages.push("You recommended this application, so another supervisor must approve it.");
  }

  if (commentRequired && !ctx.preview && !ctx.comment.trim()) {
    messages.push("A comment is required for this action.");
  }

  return { messages: messages, commentRequired: commentRequired };
}
