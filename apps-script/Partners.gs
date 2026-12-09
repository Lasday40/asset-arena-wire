// Asset Arena Wire partner sign-ups.
// A separate script from Code.gs, so the release submission form is never touched.
// Setup (about 3 minutes, signed in as david@assetarenawire.com or the account that owns the Sheet):
//   1. Go to https://script.new and name the project "Asset Arena Wire Partners".
//   2. Paste ALL of this file over the starter code and save.
//   3. Run setupPartners() once and allow access when Google asks. It adds a "Partners" tab to the Sheet.
//   4. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone.
//   5. Copy the /exec URL into config.json as "partner_endpoint", then rebuild.
// Until partner_endpoint is set, the partner form on the site opens a prefilled email instead.
//
// Updating this script later (for example after a new column): paste ALL of it over the old
// code and save, then Deploy > Manage deployments > pencil icon > Version: New version > Deploy.
// The /exec URL stays the same, so nothing changes in config.json.
//
// Each sign-up emails David (cc Maayan) with the details, and sends the partner a short
// thank-you from David saying their section page is on the way.

var SHEET_ID = '1ult7sPwjQpgynWqjk26yEU_Flys8TmLpR5NsgKDOjGg';
var NOTIFY_EMAIL = 'david@assetarenawire.com';
var CC_EMAIL = 'maayan@assetarenawire.com';
var TAB = 'Partners';

var PARTNER_HEADERS = [
  'Submitted', 'Status', 'Name', 'Email', 'Publication', 'Link', 'Type', 'Audience size',
  'Categories', 'Sport focus', 'Format', 'Notes', 'Feed link', 'Live on', 'Platform'
];

function doGet() {
  return ContentService.createTextOutput('Asset Arena Wire partner endpoint is live.');
}

function partnerSheet_() {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sheet = ss.getSheetByName(TAB);
  if (!sheet) {
    sheet = ss.insertSheet(TAB);
    sheet.getRange(1, 1, 1, PARTNER_HEADERS.length).setValues([PARTNER_HEADERS]).setFontWeight('bold');
    sheet.setFrozenRows(1);
    var rule = SpreadsheetApp.newDataValidation()
      .requireValueInList(['New', 'Contacted', 'Feed sent', 'Live', 'Declined'], true).build();
    sheet.getRange(2, 2, 1000, 1).setDataValidation(rule);
  } else if (sheet.getLastColumn() < PARTNER_HEADERS.length) {
    // An older tab: add the newer headers (Platform) without touching any rows.
    sheet.getRange(1, 1, 1, PARTNER_HEADERS.length).setValues([PARTNER_HEADERS]).setFontWeight('bold');
  }
  return sheet;
}

function setupPartners() {
  Logger.log('Partners tab ready: ' + partnerSheet_().getName());
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var p = (e && e.parameter) || {};
    if (p.company_url) return ContentService.createTextOutput('ok'); // honeypot

    var clean = function (v, max) {
      v = String(v || '').slice(0, max || 500);
      return /^[=+\-@]/.test(v) ? "'" + v : v; // block formula injection
    };
    var row = [
      new Date(), 'New', clean(p.name), clean(p.email), clean(p.publication), clean(p.link),
      clean(p.type), clean(p.audience), clean(p.categories, 600), clean(p.sport), clean(p.format),
      clean(p.notes, 3000), '', '', clean(p.platform)
    ];
    partnerSheet_().appendRow(row);

    try {
      MailApp.sendEmail({
        to: NOTIFY_EMAIL,
        cc: CC_EMAIL,
        subject: 'New Wire partner: ' + row[4],
        body: [
          'Name: ' + row[2] + ' <' + row[3] + '>',
          'Publication: ' + row[4] + ' ' + row[5],
          'Type: ' + row[6],
          'Audience: ' + row[7],
          'Categories: ' + row[8],
          'Sport focus: ' + (row[9] || 'any'),
          'Format: ' + row[10],
          'Platform: ' + (row[14] || 'not given'),
          '',
          row[11],
          '',
          'Sheet: https://docs.google.com/spreadsheets/d/' + SHEET_ID + '/edit'
        ].join('\n'),
        replyTo: /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(row[3]) ? row[3] : NOTIFY_EMAIL
      });
    } catch (mailErr) {
      // The row is saved already; a mail failure must not lose the sign-up.
    }

    // A short thank-you to the partner, so they know their section page is on the way.
    // It comes from the account that runs this script, as David, and replies go to David.
    var partnerEmail = String(p.email || '').trim();
    if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(partnerEmail)) {
      try {
        var first = String(p.name || '').trim().split(/\s+/)[0] || 'there';
        var pub = String(p.publication || '').trim() || 'your newsletter';
        MailApp.sendEmail({
          to: partnerEmail,
          name: 'David Lasday',
          replyTo: NOTIFY_EMAIL,
          subject: 'Thanks for joining the Asset Arena Wire partner network',
          body: [
            'Hey ' + first + ',',
            '',
            'Thanks for signing ' + pub + ' up as an Asset Arena Wire partner!',
            '',
            "I'm setting up your section page now. It's a private page that always has the newest " +
              'sports business press releases in your categories, ready to drop into your issue, with ' +
              "the setup steps for your platform. You'll have it from me within one business day.",
            '',
            'If anything changes in the meantime, just reply to this email.',
            '',
            'David',
            'Asset Arena Wire',
            'https://assetarenawire.com/'
          ].join('\n')
        });
      } catch (thanksErr) {
        // Same as above: never lose a sign-up over an email.
      }
    }
    return ContentService.createTextOutput('ok');
  } finally {
    lock.releaseLock();
  }
}
