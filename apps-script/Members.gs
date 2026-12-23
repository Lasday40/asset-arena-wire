// Asset Arena Wire founding member setup.
// A separate script from Code.gs and Partners.gs, run on maayan@assetarenawire.com.
// It powers the private setup page (assetarenawire.com/setup/?s=<checkout id>), keeps the
// Members sheet, saves logos to Drive and sends each new member Maayan's welcome email.
//
// Setup (signed in as maayan@assetarenawire.com):
//   1. Go to https://script.new and name the project "Asset Arena Wire Members".
//   2. Paste ALL of this file over the starter code and save.
//   3. Run setupMembers() once and allow access when Google asks. It makes the Members sheet,
//      the logo folder and the welcome email timer, and shares the sheet with
//      maayan@maayangordon.com so Maayan's Claude can fill in research.
//   4. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone.
//   5. Copy the /exec URL into config.json as "members_endpoint", then rebuild.
//   6. Project Settings > Script Properties > add STRIPE_KEY: a restricted Stripe key with
//      read access to Checkout Sessions only. Maayan pastes this herself.
//
// Updating later: paste ALL of it over the old code and save, then Deploy > Manage deployments >
// pencil icon > Version: New version > Deploy. The /exec URL stays the same.
//
// The checkout session id in the link is the member's private key. Anyone without it sees nothing.
//
// Release tracking: release pages and partner section pages send small hits here (views,
// clicks out, partner copies). They land in the Hits tab of the Members sheet, and
// rollupStats() turns them into the Release stats tab that release reports read. The
// welcome timer runs rollupStats() once an hour, so there is no extra timer to set up.

var SHARE_WITH = 'maayan@maayangordon.com';
var NOTIFY_EMAIL = 'maayan@assetarenawire.com';
var CC_WELCOME = 'david@assetarenawire.com';
var SITE = 'https://assetarenawire.com';
var TAB = 'Members';
var HITS_TAB = 'Hits';
var STATS_TAB = 'Release stats';
var HIT_HEADERS = ['Time', 'Kind', 'Release', 'Page', 'Source', 'Medium', 'Referrer', 'Target', 'Partner', 'Releases', 'Visitor'];
var STATS_HEADERS = ['Release', 'Views', 'Unique visitors', 'Clicks out', 'Share clicks', 'Views by source',
  'Partners that copied it', 'First view', 'Last view', 'Updated'];
var SHARE_LINK = /linkedin\.com\/(sharing|shareArticle|feed\/\?shareActive)|twitter\.com\/intent|x\.com\/intent|facebook\.com\/sharer/i;

var HEADERS = [
  'Session ID', 'Paid on', 'Member #', 'Company', 'Website', 'Billing email', 'Contact name', 'Contact email',
  'Media contact name', 'Media contact email', 'Media contact phone', 'Preview approver',
  'About', 'Logo URL', 'LinkedIn page', 'Upcoming news', 'List publicly', 'LinkedIn post',
  'Prefill status', 'Setup submitted', 'Welcome sent', 'Notes'
];
// Fields the member can edit on the setup page.
var MEMBER_FIELDS = {
  company: 'Company', website: 'Website', billing_email: 'Billing email',
  media_name: 'Media contact name', media_email: 'Media contact email', media_phone: 'Media contact phone',
  approver: 'Preview approver', about: 'About', linkedin: 'LinkedIn page',
  upcoming: 'Upcoming news', list_publicly: 'List publicly'
};

function props_() { return PropertiesService.getScriptProperties(); }

function sheet_() {
  var id = props_().getProperty('SHEET_ID');
  if (!id) throw new Error('Run setupMembers() first.');
  return SpreadsheetApp.openById(id).getSheetByName(TAB);
}

function setupMembers() {
  var p = props_();
  var ssId = p.getProperty('SHEET_ID');
  var ss = ssId ? SpreadsheetApp.openById(ssId) : SpreadsheetApp.create('Asset Arena Wire Members');
  var sh = ss.getSheetByName(TAB) || ss.getSheets()[0].setName(TAB);
  sh.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]).setFontWeight('bold');
  sh.setFrozenRows(1);
  p.setProperty('SHEET_ID', ss.getId());
  try { ss.addEditor(SHARE_WITH); } catch (err) { Logger.log('Share skipped: ' + err); }

  if (!p.getProperty('LOGO_FOLDER_ID')) {
    var folder = DriveApp.createFolder('Asset Arena Wire Member Logos');
    p.setProperty('LOGO_FOLDER_ID', folder.getId());
    try { folder.addEditor(SHARE_WITH); } catch (err) {}
  }
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'sendWelcomes') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('sendWelcomes').timeBased().everyMinutes(10).create();
  Logger.log('Members sheet: ' + ss.getUrl());
}

// ---------- helpers ----------

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function validSession_(s) { return /^cs_(live|test)_[A-Za-z0-9]{20,}$/.test(s || ''); }

function findRow_(sh, s) {
  var last = sh.getLastRow();
  if (last < 2) return 0;
  var ids = sh.getRange(2, 1, last - 1, 1).getValues();
  for (var i = 0; i < ids.length; i++) if (ids[i][0] === s) return i + 2;
  return 0;
}

function readRow_(sh, row) {
  var vals = sh.getRange(row, 1, 1, HEADERS.length).getValues()[0];
  var o = {};
  HEADERS.forEach(function (h, i) { o[h] = vals[i]; });
  return o;
}

function setCells_(sh, row, map) {
  Object.keys(map).forEach(function (h) {
    var col = HEADERS.indexOf(h) + 1;
    if (col > 0) sh.getRange(row, col).setValue(map[h]);
  });
}

// Looks the checkout up in Stripe and adds the member's first row.
function rowFromStripe_(sh, s) {
  var key = props_().getProperty('STRIPE_KEY');
  if (!key) return 0;
  var res = UrlFetchApp.fetch('https://api.stripe.com/v1/checkout/sessions/' + encodeURIComponent(s), {
    headers: { Authorization: 'Bearer ' + key }, muteHttpExceptions: true
  });
  if (res.getResponseCode() !== 200) return 0;
  var cs = JSON.parse(res.getContentText());
  if (cs.payment_status !== 'paid' || !cs.metadata || cs.metadata.plan !== 'founding_member') return 0;
  var d = cs.customer_details || {};
  var site = '';
  (cs.custom_fields || []).forEach(function (f) {
    if (f.key === 'companywebsite' && f.text && f.text.value) site = f.text.value;
  });
  if (site && !/^https?:\/\//.test(site)) site = 'https://' + site;
  var company = d.business_name || d.name || '';
  var row = new Array(HEADERS.length).fill('');
  row[HEADERS.indexOf('Session ID')] = s;
  row[HEADERS.indexOf('Paid on')] = new Date(cs.created * 1000);
  row[HEADERS.indexOf('Company')] = company;
  row[HEADERS.indexOf('Website')] = site;
  row[HEADERS.indexOf('Billing email')] = d.email || '';
  row[HEADERS.indexOf('Prefill status')] = 'Basics only';
  sh.appendRow(row);
  return sh.getLastRow();
}

function publicMember_(r) {
  return {
    company: r['Company'], website: r['Website'], billing_email: r['Billing email'],
    media_name: r['Media contact name'], media_email: r['Media contact email'],
    media_phone: r['Media contact phone'], approver: r['Preview approver'], about: r['About'],
    logo_url: r['Logo URL'], linkedin: r['LinkedIn page'], upcoming: r['Upcoming news'],
    list_publicly: r['List publicly'], post: r['LinkedIn post'], member_number: r['Member #'],
    prefill_status: r['Prefill status'], submitted: r['Setup submitted'] ? true : false
  };
}

// ---------- web app ----------

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.action !== 'member') return ContentService.createTextOutput('Asset Arena Wire members endpoint is live.');
  if (!validSession_(p.s)) return json_({ ok: false, error: 'not_found' });
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var sh = sheet_();
    var row = findRow_(sh, p.s) || rowFromStripe_(sh, p.s);
    if (!row) return json_({ ok: false, error: 'not_found' });
    return json_({ ok: true, member: publicMember_(readRow_(sh, row)) });
  } finally { lock.releaseLock(); }
}

function doPost(e) {
  var body = {};
  try { body = JSON.parse(e.postData.contents); } catch (err) { return json_({ ok: false, error: 'bad_request' }); }
  if (body.action === 'hit') {
    try { logHit_(body); } catch (err) {}
    return ContentService.createTextOutput('ok');
  }
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    if (body.action !== 'save' || !validSession_(body.s)) return json_({ ok: false, error: 'bad_request' });
    var sh = sheet_();
    var row = findRow_(sh, body.s) || rowFromStripe_(sh, body.s);
    if (!row) return json_({ ok: false, error: 'not_found' });

    var clean = function (v, max) { return String(v == null ? '' : v).replace(/[\u0000-\u001f]+/g, ' ').trim().slice(0, max || 2000); };
    var updates = {};
    var f = body.fields || {};
    Object.keys(MEMBER_FIELDS).forEach(function (k) {
      if (k in f) updates[MEMBER_FIELDS[k]] = clean(f[k], k === 'about' || k === 'upcoming' ? 3000 : 300);
    });

    if (body.logo && body.logo.data) {
      var bytes = Utilities.base64Decode(body.logo.data);
      if (bytes.length <= 8 * 1024 * 1024) {
        var company = updates['Company'] || readRow_(sh, row)['Company'] || 'member';
        var blob = Utilities.newBlob(bytes, clean(body.logo.type, 60) || 'image/png',
          company.replace(/[^A-Za-z0-9 ._-]/g, '') + ' logo ' + clean(body.logo.name, 80));
        var file = DriveApp.getFolderById(props_().getProperty('LOGO_FOLDER_ID')).createFile(blob);
        updates['Logo URL'] = file.getUrl();
      }
    }
    updates['Setup submitted'] = new Date();
    setCells_(sh, row, updates);

    var r = readRow_(sh, row);
    MailApp.sendEmail({
      to: NOTIFY_EMAIL,
      subject: 'Setup saved: ' + r['Company'],
      body: r['Company'] + ' saved their founding member setup.\n\nMembers sheet: ' +
        SpreadsheetApp.openById(props_().getProperty('SHEET_ID')).getUrl()
    });
    return json_({ ok: true, member: publicMember_(r) });
  } finally { lock.releaseLock(); }
}

// ---------- welcome email ----------
// Runs every 10 minutes. Sends Maayan's welcome to each row whose Prefill status is "Ready"
// (set by Maayan's Claude after research) and whose Welcome sent is empty. It goes to Contact email,
// or the billing email from checkout when Contact email is blank, with David cc'd.

function firstName_(name) { return String(name || '').trim().split(/\s+/)[0] || ''; }

function welcomeHtml_(r) {
  var link = SITE + '/setup/?s=' + encodeURIComponent(r['Session ID']);
  var hi = firstName_(r['Contact name']);
  var num = r['Member #'] ? ' #' + r['Member #'] : '';
  var esc = function (t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'); };
  return '<div style="font-family:Arial,sans-serif;font-size:14px;line-height:1.55;color:#111">' +
    '<p>Hey ' + esc(hi || 'there') + '!</p>' +
    '<p>Thank you so much for joining as a Founding Member' + esc(num) + ' of Asset Arena Wire, we\'re so excited to have ' +
    esc(r['Company']) + ' with us from the start! I\'m Maayan, David\'s partner on the wire, and I\'ll be the one getting you set up.</p>' +
    '<p>We set up a private page for you with your details already filled in, your Founding Member badge, and an announcement post you can share on LinkedIn. It takes about five minutes to check everything:<br>' +
    '<a href="' + link + '">' + link + '</a></p>' +
    '<p>As a Founding Member you get unlimited releases for the year, priority review and the Founding Member label on every release, and your founding rate stays locked in for as long as you\'re a member. Whenever you have news, just submit it at <a href="' + SITE + '/submit/">' + SITE + '/submit/</a> and we\'ll send you a private preview to approve before anything goes live.</p>' +
    '<p>And what\'s coming up for ' + esc(r['Company']) + ' over the next few months? We\'d love to get it all on our calendar so each announcement goes out right on time.</p>' +
    '<p>With love and gratitude,<br>Maayan Gordon<br>Partner, Strategy &amp; Growth at Asset Arena Wire<br>' +
    '<a href="https://www.linkedin.com/in/maayangordon/">Connect with Me on LinkedIn</a><br>' +
    '<a href="' + SITE + '/">assetarenawire.com</a></p></div>';
}

function sendWelcomes() {
  var sh = sheet_();
  var last = sh.getLastRow();
  for (var row = 2; row <= last; row++) {
    var r = readRow_(sh, row);
    var to = r['Contact email'] || r['Billing email'];
    if (r['Prefill status'] !== 'Ready' || r['Welcome sent'] || !to) continue;
    GmailApp.sendEmail(to, 'Welcome to Asset Arena Wire, Founding Member' + (r['Member #'] ? ' #' + r['Member #'] : ''),
      'Your setup page: ' + SITE + '/setup/?s=' + r['Session ID'],
      { htmlBody: welcomeHtml_(r), cc: CC_WELCOME, name: 'Maayan Gordon' });
    setCells_(sh, row, { 'Welcome sent': new Date() });
  }
  rollupIfDue_();
}

// ---- Release tracking ----

function tab_(name, headers) {
  var ss = SpreadsheetApp.openById(props_().getProperty('SHEET_ID'));
  var sh = ss.getSheetByName(name);
  if (!sh) {
    sh = ss.insertSheet(name);
    sh.getRange(1, 1, 1, headers.length).setValues([headers]).setFontWeight('bold');
    sh.setFrozenRows(1);
  }
  return sh;
}

// A cell value from a page visit. Strips control characters and never lets text start a formula.
function cell_(v, max) {
  var t = String(v == null ? '' : v).replace(/[\u0000-\u001f]+/g, ' ').trim().slice(0, max || 200);
  return /^[=+\-@]/.test(t) ? "'" + t : t;
}

function logHit_(b) {
  var kind = String(b.kind || '');
  if (['view', 'click', 'copy'].indexOf(kind) < 0) return;
  var page = String(b.page || '');
  if (page.charAt(0) !== '/') return;
  var slug = String(b.release || '');
  if (slug && !/^[a-z0-9-]{1,140}$/.test(slug)) return;
  if (kind !== 'copy' && !slug) return;
  tab_(HITS_TAB, HIT_HEADERS).appendRow([
    new Date(), kind, slug, cell_(page), cell_(b.source, 80).toLowerCase(), cell_(b.medium, 40),
    cell_(b.ref, 120).toLowerCase(), cell_(b.target, 300), cell_(b.partner, 80), cell_(b.releases, 3000), cell_(b.v, 40)
  ]);
}

function rollupIfDue_() {
  var last = Number(props_().getProperty('LAST_ROLLUP') || 0);
  if (Date.now() - last < 55 * 60 * 1000) return;
  try { rollupStats(); } catch (err) {}
}

// Rebuilds the Release stats tab from every hit. Safe to run any time.
function rollupStats() {
  var rows = tab_(HITS_TAB, HIT_HEADERS).getDataRange().getValues().slice(1);
  var S = {};
  var get = function (slug) {
    return S[slug] || (S[slug] = { views: 0, vis: {}, clicks: 0, shares: 0, src: {}, partners: {}, first: null, last: null });
  };
  rows.forEach(function (r) {
    var t = r[0], kind = r[1], slug = r[2];
    if (kind === 'copy') {
      String(r[9]).split(/\s+/).filter(function (x) { return /^[a-z0-9-]{1,140}$/.test(x); }).forEach(function (s) {
        var o = get(s); var who = r[8] || 'unknown';
        o.partners[who] = (o.partners[who] || 0) + 1;
      });
      return;
    }
    if (!slug) return;
    var o = get(slug);
    if (kind === 'view') {
      o.views++;
      if (r[10]) o.vis[r[10]] = 1;
      var src = r[4] || r[6] || 'direct';
      o.src[src] = (o.src[src] || 0) + 1;
      if (!o.first || t < o.first) o.first = t;
      if (!o.last || t > o.last) o.last = t;
    } else if (kind === 'click') {
      if (SHARE_LINK.test(String(r[7]))) o.shares++; else o.clicks++;
    }
  });
  var list = function (m) {
    return Object.keys(m).sort(function (a, b) { return m[b] - m[a]; }).map(function (k) { return k + ': ' + m[k]; }).join(', ');
  };
  var now = new Date();
  var out = Object.keys(S).sort().map(function (slug) {
    var o = S[slug];
    return [slug, o.views, Object.keys(o.vis).length, o.clicks, o.shares, list(o.src), list(o.partners), o.first || '', o.last || '', now];
  });
  var sh = tab_(STATS_TAB, STATS_HEADERS);
  if (sh.getLastRow() > 1) sh.getRange(2, 1, sh.getLastRow() - 1, STATS_HEADERS.length).clearContent();
  if (out.length) sh.getRange(2, 1, out.length, STATS_HEADERS.length).setValues(out);
  props_().setProperty('LAST_ROLLUP', String(Date.now()));
}
