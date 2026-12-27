// Asset Arena Wire outbox: sends release previews and live links, and logs replies.
// A separate script, run on the wire inbox that should send the emails.
//
// Setup (signed in as that inbox):
//   1. Go to https://script.new and name the project "Asset Arena Wire Outbox".
//   2. Paste ALL of this file over the starter code and save.
//   3. Run setupOutbox() once and allow access when Google asks.
//
// How it works: the release task adds a row to the private Outbox sheet with Status "Ready".
// Every 10 minutes this script sends each Ready row, then writes the latest reply from the
// recipient into the same row. To stop all sending, delete the timer under Triggers.

var OUTBOX_ID = '1IJy-vcgybH5mvvwVYxllqQN1hzecqixHoRwxgeFHcxw';
var SITE = 'https://assetarenawire.com/';
var MAX_PER_RUN = 5;

// Columns, in order.
var C = { status: 0, kind: 1, slug: 2, to: 3, cc: 4, subject: 5, body: 6, queued: 7, sent: 8,
  thread: 9, replyFrom: 10, replyAt: 11, replyText: 12, notes: 13 };

function outbox_() { return SpreadsheetApp.openById(OUTBOX_ID).getSheets()[0]; }

function setupOutbox() {
  outbox_();
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'runOutbox') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('runOutbox').timeBased().everyMinutes(10).create();
  runOutbox();
  Logger.log('Outbox is running.');
}

function runOutbox() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return;
  try {
    var sh = outbox_();
    var rows = sh.getDataRange().getValues();
    var sent = 0;
    for (var i = 1; i < rows.length; i++) {
      var r = rows[i];
      if (r[C.status] === 'Ready' && sent < MAX_PER_RUN) { send_(sh, i + 1, r); sent++; }
      else if (r[C.status] === 'Sent' || r[C.status] === 'Replied') logReply_(sh, i + 1, r);
    }
  } finally { lock.releaseLock(); }
}

function set_(sh, row, col, v) { sh.getRange(row, col + 1).setValue(v); }

function send_(sh, row, r) {
  var to = String(r[C.to]).trim();
  var body = String(r[C.body]);
  if (!/^[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+$/.test(to) || body.indexOf(SITE) < 0 || !r[C.subject]) {
    set_(sh, row, C.status, 'Error: check address, subject and link');
    return;
  }
  // Mark first, so a failure part way can never send the same email twice.
  set_(sh, row, C.status, 'Sending');
  SpreadsheetApp.flush();
  var options = { name: 'Maayan Gordon' };
  if (r[C.cc]) options.cc = String(r[C.cc]);
  var msg = GmailApp.createDraft(to, String(r[C.subject]), body, options).send();
  set_(sh, row, C.sent, new Date());
  set_(sh, row, C.thread, msg.getThread().getId());
  set_(sh, row, C.status, 'Sent');
}

function logReply_(sh, row, r) {
  var id = String(r[C.thread]);
  var thread = id ? GmailApp.getThreadById(id) : null;
  if (!thread) {
    // Rows sent by hand have no thread id yet, so find it by recipient and subject.
    var found = GmailApp.search('to:' + r[C.to] + ' subject:"' + String(r[C.subject]).replace(/"/g, '') + '"', 0, 1);
    if (!found.length) return;
    thread = found[0];
    set_(sh, row, C.thread, thread.getId());
  }
  var to = String(r[C.to]).toLowerCase();
  var since = r[C.sent] ? new Date(r[C.sent]).getTime() : 0;
  var replies = thread.getMessages().filter(function (m) {
    return m.getFrom().toLowerCase().indexOf(to) >= 0 && m.getDate().getTime() > since;
  });
  if (!replies.length) return;
  var m = replies[replies.length - 1];
  if (r[C.replyAt] && new Date(r[C.replyAt]).getTime() === m.getDate().getTime()) return;
  var text = m.getPlainBody().slice(0, 3000);
  if (/^[=+\-@]/.test(text)) text = "'" + text;
  set_(sh, row, C.replyFrom, to);
  set_(sh, row, C.replyAt, m.getDate());
  set_(sh, row, C.replyText, text);
  set_(sh, row, C.status, 'Replied');
}
