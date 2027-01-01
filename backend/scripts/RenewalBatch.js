/**
 * Nightly batch: decides which licenses to expire and who to remind.
 *
 * ctx.today     "YYYY-MM-DD"
 * ctx.licenses  [{ licenseId, number, typeName, firstName, expiresOn, renewalOpen }]
 *               (ACTIVE licenses only)
 *
 * Reminders go out at 90, 60 and 30 days. A reminder's key contains the license, its
 * expiry date and the threshold, so running the batch twice never reminds twice, and a
 * missed night is caught up by the next run.
 */
function RenewalBatch(ctx) {
  "use strict";
  var THRESHOLDS = [30, 60, 90];
  var DAY_MS = 24 * 60 * 60 * 1000;
  var expire = [];
  var reminders = [];

  // Date.UTC avoids daylight-saving shifts in calendar arithmetic.
  function dayNumber(iso) {
    var p = iso.split("-").map(Number);
    return Date.UTC(p[0], p[1] - 1, p[2]) / DAY_MS;
  }

  var today = dayNumber(ctx.today);
  ctx.licenses.forEach(function (license) {
    var daysLeft = dayNumber(license.expiresOn) - today;

    // The expiry date itself is still a valid day.
    if (daysLeft < 0) {
      expire.push(license.licenseId);
      return;
    }
    if (license.renewalOpen) {
      return;
    }
    var threshold = THRESHOLDS.find(function (days) {
      return daysLeft <= days;
    });
    if (threshold === undefined) {
      return;
    }
    reminders.push({
      licenseId: license.licenseId,
      dedupeKey: ["renewal", license.licenseId, license.expiresOn, threshold].join(":"),
      template: "renewal_reminder_" + threshold,
      subject: "License " + license.number + " expires on " + license.expiresOn,
      body:
        "Dear " + license.firstName + ",\n\nYour " + license.typeName +
        " license expires in " + daysLeft + (daysLeft === 1 ? " day" : " days") +
        ". Please submit your renewal."
    });
  });

  return { expire: expire, reminders: reminders };
}
