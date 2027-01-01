/**
 * Runs AFTER an application changes status, in the same database transaction.
 * Returns the notifications to queue for the applicant.
 *
 * ctx.action, ctx.comment
 * ctx.application  { number, kind, typeName, firstName }
 * ctx.license      { number, expiresOn } once approved, otherwise null
 */
function ApplicationActionAfter(ctx) {
  "use strict";
  var app = ctx.application;
  var greeting = "Dear " + app.firstName + ",\n\n";
  var subjectName = app.typeName + (app.kind === "RENEWAL" ? " renewal" : " application");

  function note(subject, text) {
    return { notifications: [{ template: ctx.action, subject: subject, body: greeting + text }] };
  }

  switch (ctx.action) {
    case "submit":
      return note(
        "We received your " + subjectName,
        "Your reference number is " + app.number + ". We will write again when it is reviewed."
      );
    case "request_info":
      return note(
        "More information needed for " + app.number,
        "We need the following to continue your " + subjectName + ":\n\n" + ctx.comment
      );
    case "approve":
      return note(
        "Your " + subjectName + " is approved",
        "License " + ctx.license.number + " is valid through " + ctx.license.expiresOn + "."
      );
    case "deny":
      return note(
        "Decision on " + app.number,
        "Your " + subjectName + " was denied for this reason:\n\n" + ctx.comment
      );
    default:
      // Internal steps are recorded in the audit log but do not notify the applicant.
      return { notifications: [] };
  }
}
