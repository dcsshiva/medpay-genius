"""Ports the approved HRMS prototype script into src/hrms/prototype.ts.
Every change is an exact, asserted text patch so the screens and logic stay 1:1."""
import re, sys
SRC = 'scripts/prototype/index.html'
OUT = 'src/hrms/prototype.ts'
html = open(SRC).read()
lines = html.split('\n')
script = '\n'.join(lines[205:2392])   # contents between <script> (line 205) and </script> (line 2393)

def rep(old, new, count=1):
    global script
    c = script.count(old)
    if c != count:
        sys.exit(f'PATCH FAILED ({c} matches, expected {count}):\n{old[:200]}')
    script = script.replace(old, new)

def rep_re(pattern, new, count=1):
    global script
    new_script, n = re.subn(pattern, new, script, flags=re.S)
    if n != count:
        sys.exit(f'REGEX PATCH FAILED ({n}): {pattern[:120]}')
    script = new_script

# ── 1. data comes from the database (env.data), not hard-coded arrays ──
rep_re(r'const STAFF = \[.*?\];\n', 'const STAFF = env.data.STAFF;\n')
rep_re(r'const ATTENDANCE = \{.*?\};\n', 'const ATTENDANCE = env.data.ATTENDANCE;\n')
rep_re(r'let TASKS = \[.*?\];\n', 'let TASKS = env.data.TASKS;\n')
rep_re(r'let LEAVES = \[.*?\];\n', 'let LEAVES = env.data.LEAVES;\n')
rep_re(r'let UNITS = \[.*?\];\n', 'let UNITS = env.data.UNITS;\n')
rep_re(r'let DEPARTMENTS = \[.*?\];\n', 'let DEPARTMENTS = env.data.DEPARTMENTS;\n')
rep_re(r'let DESIGNATIONS = \[.*?\];\n', 'let DESIGNATIONS = env.data.DESIGNATIONS;\n')
rep('const DEMO_STAFF_ID = "2100367";\nconst ADMIN_CREDS = {username:"admin", password:"admin123"};',
    'const ADMIN_CREDS = {username:"admin", password:""}; // admin accounts sign in through Supabase Auth')
rep_re(r'let SHIFT_MASTER = \[\n.*?\n\];\n', 'let SHIFT_MASTER = env.data.SHIFT_MASTER;\n')
rep_re(r'let PAYROLL_SETTINGS = \{\n.*?\n\};\n', 'let PAYROLL_SETTINGS = env.data.PAYROLL_SETTINGS;\n')
rep_re(r'let HOLIDAYS = \[.*?\];\n', 'let HOLIDAYS = env.data.HOLIDAYS;\n')
rep_re(r'let TASK_TEMPLATES = \[\n.*?\n\];\n', 'let TASK_TEMPLATES = env.data.TASK_TEMPLATES;\n')
rep('let ROSTER = {}; // admin per-date overrides', 'let ROSTER = env.data.ROSTER; // admin per-date overrides')
rep("function escapeAttr(s){ return String(s).replace(/\"/g,'&quot;'); }",
    "function escapeHTML(s){ return String(s).replace(/[&<>\"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c])); }\nfunction escapeAttr(s){ return escapeHTML(s); }")

# ── 2. local date (IST) instead of UTC for "today" stamps ──
rep('new Date().toISOString().slice(0,10)', 'todayISO()', 12)

# ── 3. pay-cycle length: completed cycles use the prototype rule (days on record);
#       a cycle still in progress uses the full cycle length so mid-month figures aren't inflated ──
rep('  const cycleLen = records.length;',
    '  const cycleLen = (env.cycle.complete ? records.length : env.cycle.dates.length) || 1;')

# ── 4. staff sign-in through Supabase Auth ──
rep("""    '<h2 style="font-size:18px;">Selvantra HRMS</h2>'+""",
    """    '<h2 style="font-size:18px;">WestMed Payroll System</h2>'+""")
rep("""    '<input id="staffIdInput" class="mono" placeholder="Staff Code, e.g. '+DEMO_STAFF_ID+'" inputmode="numeric" />'+""",
    """    '<input id="staffIdInput" class="mono" placeholder="Staff Code" inputmode="numeric" />'+""")
rep("""    '<div class="hint">Demo: password = staff code (temporary password until changed).</div>'+""",
    """    '<div class="hint">First sign-in: your password is your Staff Code until you change it.</div>'+""")
rep("""    '<div class="section-title" style="margin-top:18px;">Try a demo ID</div>'+
    '<div class="chip-row">'+ sample.map(e=>'<span class="chip" data-id="'+e.empNo+'">'+e.empNo+' &middot; '+e.name.split(' ')[0]+'</span>').join('') +'</div>'+
""", "")
rep("""  staffView.querySelectorAll('.chip').forEach(c=> c.onclick = ()=>{
    document.getElementById('staffIdInput').value = c.dataset.id;
    document.getElementById('staffPwInput').value = c.dataset.id;
  });
""", "")
rep("  const sample = STAFF.slice(0,6);\n", "")
rep("""function tryStaffLogin(id, pw){
  const s = STAFF.find(x=>x.empNo===id);
  if(!s){ renderStaffLogin('No staff found with code "'+id+'".'); return; }
  if(s.password !== pw){ renderStaffLogin('Incorrect password for '+id+'. (Demo password = staff code)'); return; }
  currentStaff = id;
  staffTab = 'overview';
  claimSession(id);
  renderStaffDashboard();
}""", """async function tryStaffLogin(id, pw){
  if(!id || !pw){ renderStaffLogin('Enter your Staff Code and password.'); return; }
  const btn = document.getElementById('staffLoginBtn');
  if(btn){ btn.disabled = true; btn.textContent = 'Signing in…'; }
  staffTab = 'overview';
  const res = await env.auth.staffSignIn(id, pw);
  if(res && res.error){ renderStaffLogin(res.error); }
  // on success the app loads live data and calls applySession()
}""")
rep("  document.getElementById('logoutBtn').onclick = ()=>{ releaseSession(); currentStaff=null; renderStaffLogin(); };",
    "  document.getElementById('logoutBtn').onclick = ()=>{ env.auth.signOut(); };")

# ── 5. admin / manager sign-in through Supabase Auth ──
rep("""    '<input id="adminUserInput" placeholder="Username" value="admin" />'+""",
    """    '<input id="adminUserInput" placeholder="Username, email or Staff Code" />'+""")
rep("""    '<div class="hint">Demo — Admin: admin / admin123 &middot; Manager: 2100259 / 2100259 (NIVEDHA V, Role = Manager in Staff Master)</div>'+""",
    """    '<div class="hint">Administrator: your WestMed admin username or email. Manager: your Staff Code and password (Role = Manager in Staff Master).</div>'+""")
rep("""  const doLogin = ()=>{
    const u = document.getElementById('adminUserInput').value.trim();
    const p = document.getElementById('adminPwInput').value.trim();
    if(u===ADMIN_CREDS.username && p===ADMIN_CREDS.password){
      adminLoggedIn=true; currentAdminAccount={username:u, name:'Administrator', role:'admin'};
      adminTab = ADMIN_TABS_BY_ROLE.admin[0]; claimSession(u); renderAdmin(); return;
    }
    const s = STAFF.find(x=>x.empNo===u && x.password===p);
    if(s && s.role==='Manager'){
      adminLoggedIn=true; currentAdminAccount={username:s.empNo, name:s.name, role:'manager'};
      adminTab = ADMIN_TABS_BY_ROLE.manager[0]; claimSession(s.empNo); renderAdmin(); return;
    }
    renderAdminLogin(s ? 'This staff account is not set up for console access (Role must be Manager).' : 'Incorrect username or password.');
  };""", """  const doLogin = async ()=>{
    const u = document.getElementById('adminUserInput').value.trim();
    const p = document.getElementById('adminPwInput').value.trim();
    if(!u || !p){ renderAdminLogin('Enter your username and password.'); return; }
    const btn = document.getElementById('adminLoginBtn');
    if(btn){ btn.disabled = true; btn.textContent = 'Signing in…'; }
    const res = await env.auth.adminSignIn(u, p);
    if(res && res.error){ renderAdminLogin(res.error); }
    // on success the app loads live data and calls applySession()
  };""")
rep("  document.getElementById('adminLogoutBtn').onclick = ()=>{ releaseSession(); adminLoggedIn=false; currentAdminAccount=null; renderAdmin(); };",
    "  document.getElementById('adminLogoutBtn').onclick = ()=>{ env.auth.signOut(); };")

# ── 6. change password through Supabase Auth ──
rep("""  document.getElementById('cpSubmit').onclick = ()=>{
    const cur = document.getElementById('cpCurrent').value;
    const nw = document.getElementById('cpNew').value;
    const cf = document.getElementById('cpConfirm').value;
    const err = document.getElementById('cpError');
    let currentPw, applyNew;
    if(kind==='staff'){
      const emp = findStaff(currentStaff);
      currentPw = emp.password;
      applyNew = ()=>{ emp.password = nw; };
    } else if(currentAdminAccount.role==='admin'){
      currentPw = ADMIN_CREDS.password;
      applyNew = ()=>{ ADMIN_CREDS.password = nw; };
    } else {
      const emp = findStaff(currentAdminAccount.username);
      currentPw = emp.password;
      applyNew = ()=>{ emp.password = nw; };
    }
    if(cur !== currentPw){ err.textContent = 'Current password is incorrect.'; return; }
    if(!nw || nw.length < 4){ err.textContent = 'New password must be at least 4 characters.'; return; }
    if(nw !== cf){ err.textContent = 'New password and confirmation do not match.'; return; }
    applyNew();
    modalRoot.innerHTML = '';
    alert('Password updated.');
  };""", """  document.getElementById('cpSubmit').onclick = async ()=>{
    const cur = document.getElementById('cpCurrent').value;
    const nw = document.getElementById('cpNew').value;
    const cf = document.getElementById('cpConfirm').value;
    const err = document.getElementById('cpError');
    if(!cur){ err.textContent = 'Enter your current password.'; return; }
    if(!nw || nw.length < 4){ err.textContent = 'New password must be at least 4 characters.'; return; }
    if(nw !== cf){ err.textContent = 'New password and confirmation do not match.'; return; }
    const isStaffAccount = kind==='staff' || (currentAdminAccount && currentAdminAccount.role==='manager');
    const res = await env.auth.changePassword(isStaffAccount, cur, nw);
    if(res && res.error){ err.textContent = res.error; return; }
    modalRoot.innerHTML = '';
    alert('Password updated.');
  };""")

# ── 7. single active session is handled by the app (Supabase realtime), not localStorage ──
rep_re(r"const DEVICE_ID = \(function\(\)\{.*?\n\}\);\nfunction handleSessionTakeover\(\)\{",
       "function claimSession(){}\nfunction releaseSession(){}\nfunction handleSessionTakeover(){")

# ── 8. new leave / task records get their real ID from the database (L023, T045 …) ──
rep("const rec = {id:'L'+String(LEAVES.length+1).padStart(3,'0'), empNo, type,",
    "const rec = {id:env.tempId('L'), empNo, type,")
rep("TASKS.push({id:'T'+String(TASKS.length+1).padStart(3,'0'), title,",
    "TASKS.push({id:env.tempId('T'), title,")
rep("TASK_TEMPLATES.push({id:'TT'+(TASK_TEMPLATES.length+1), title:v.title, description:v.description});",
    "TASK_TEMPLATES.push({id:nextMasterCode(TASK_TEMPLATES.map(t=>({code:t.id})),'TT'), title:v.title, description:v.description});")
rep("""<input id="lvDate" type="date" value="2026-09-25">""", """<input id="lvDate" type="date" value="'+todayISO()+'">""")
# ── 8b. CL / Permission goes only to the staff member's own (active) reporting manager ──
rep("""  const managers = STAFF.filter(m=>m.role==='Manager');
  const sameUnitStaff""", """  const myMgr = (emp.reportingManager && findStaff(emp.reportingManager) && findStaff(emp.reportingManager).active!==false) ? findStaff(emp.reportingManager) : null;
  const sameUnitStaff""")
rep("""        (managers.length ? managers.map(m=>'<option value="'+m.empNo+'" '+(emp.reportingManager===m.empNo?'selected':'')+'>'+m.name+'</option>').join('')
          : '<option value="">No managers set up — Administrator will approve</option>')+
      '</select></div>'+""", """        (myMgr ? '<option value="'+myMgr.empNo+'" selected>'+escapeHTML(myMgr.name)+' ('+myMgr.empNo+')</option>'
          : '<option value="">No reporting manager assigned — please contact HR/Admin</option>')+
      '</select></div>'+
      (myMgr ? '' : '<div class="error-text">You can\\'t apply until HR/Admin assigns your reporting manager in Staff Master.</div>')+""")
rep("""<button class="btn" style="width:100%;" id="lvSubmit">Submit request</button>""",
    """<button class="btn" style="width:100%;'+(myMgr?'':'opacity:.5;cursor:not-allowed;')+'" id="lvSubmit" '+(myMgr?'':'disabled')+'>Submit request</button>""")
rep("""    const err = document.getElementById('lvError');
    if(!altEmpNo){""", """    const err = document.getElementById('lvError');
    if(!myMgr){ err.textContent = 'No reporting manager assigned — please contact HR/Admin.'; return; }
    if(!altEmpNo){""")
rep("""reportingManager: document.getElementById('lvManager').value || '', altEmpNo};""", """reportingManager: myMgr.empNo, altEmpNo};""")

# ── 9. Staff Master: passwords are never shown; typing a new one resets it ──
rep("""      '<td><input class="editable mono" data-field="password" value="'+escapeAttr(e.password)+'"></td>'+""",
    """      '<td><input class="editable mono" data-field="password" type="password" value="" placeholder="set new…" autocomplete="new-password" style="width:110px;"></td>'+""")
rep("""      const field = inp.dataset.field;
      const numericFields = ['netSalary','monthlyCL','monthlyPermissionHours'];""",
    """      const field = inp.dataset.field;
      if(field==='password'){
        const pw = inp.value.trim(); inp.value = '';
        if(pw.length < 4){ alert('Password must be at least 4 characters.'); return; }
        env.setStaffPassword(id, pw).then(r=> alert(r && r.error ? 'Could not set password: '+r.error : 'Password updated for '+s.name+'.'));
        return;
      }
      const numericFields = ['netSalary','monthlyCL','monthlyPermissionHours'];""")
rep("""    '<input class="search" id="staffSearch" placeholder="Search staff..." value="'+escapeAttr(staffQuery)+'" />'+
    '<button class="btn" id="addStaffBtn">+ Add staff</button>'+""",
    """    '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;"><input class="search" id="staffSearch" placeholder="Search staff..." value="'+escapeAttr(staffQuery)+'" />'+
      '<select id="staffStatusSel" title="Show active staff or staff who have left"><option value="active">Active staff</option><option value="inactive">Inactive staff</option></select></div>'+
    '<div style="display:flex;gap:8px;flex-wrap:wrap;">'+
      '<button class="iconbtn" id="createLoginsBtn" title="Create sign-in accounts for staff who don\\'t have one yet (password = Staff Code)">Create missing logins</button>'+
      '<button class="btn" id="addStaffBtn">+ Add staff</button>'+
    '</div>'+""")
rep("""  document.getElementById('addStaffBtn').onclick = openAddStaffForm;""",
    """  document.getElementById('addStaffBtn').onclick = openAddStaffForm;
  document.getElementById('createLoginsBtn').onclick = async ()=>{
    const b = document.getElementById('createLoginsBtn'); b.disabled = true; b.textContent = 'Creating…';
    const r = await env.ensureAllLogins();
    b.disabled = false; b.textContent = 'Create missing logins';
    alert(r && r.error ? 'Could not create logins: '+r.error
      : (r.created+' login(s) created. Each staff member signs in with their Staff Code; the first password is the Staff Code.'+(r.failed && r.failed.length ? '\\n\\nFailed: '+r.failed.map(f=>f.emp_no+' ('+f.error+')').join(', ') : '')));
  };""")
rep(""" Changes here persist for this browser session only — wire this table to the live `staff` table in Supabase when this ships inside the Lovable project.""",
    """ Password: type a new one to reset that staff member\\'s sign-in password (it is never displayed). "Create missing logins" gives every staff member without an account a login with their Staff Code as the first password.""")

# ── 10. new staff start with no attendance (real punches come from the biometric import) ──
rep("""  const ref = ATTENDANCE[Object.keys(ATTENDANCE)[0]].records;
  return ref.map(r=> r.status==='WO' ? {date:r.date, status:'WO'} : {date:r.date, status:'P', in:'09:00', out:'18:00'});""",
    """  return [];""")

# ── 11. helpers that assumed the first employee has a full attendance list ──
rep("""  const anyAtt = ATTENDANCE[Object.keys(ATTENDANCE)[0]];
  if(!anyAtt) return [];
  return anyAtt.records.map(r0=>{""", """  const anyAtt = {records: allCycleDates().map(d=>({date:d}))};
  if(!anyAtt.records.length) return [];
  return anyAtt.records.map(r0=>{""")
rep("""  const anyAtt = ATTENDANCE[Object.keys(ATTENDANCE)[0]];
  if(!anyAtt || !anyAtt.records.length) return null;
  return anyAtt.records.reduce((max,r)=> r.date>max?r.date:max, anyAtt.records[0].date);""",
    """  const dates = allCycleDates();
  return dates.length ? dates[dates.length-1] : null;""")

# ── 12. branding ──
rep("""          '<div style="font-weight:700;font-size:16px;">Selvantra Technologies</div>'+""",
    """          '<div style="font-weight:700;font-size:16px;">'+env.orgName+'</div>'+""")
rep("— Selvantra HRMS now opens full-screen like an app", "— WestMed Payroll System now opens full-screen like an app")

# ── 13. cycle label is live; boot is driven by the app ──
rep('const CYCLE_LABEL_JS = "25 Aug 2026 - 24 Sep 2026";', 'let CYCLE_LABEL_JS = env.cycle.label;')
rep("""/* ================= init ================= */
renderStaffLogin();
if('serviceWorker' in navigator){
  window.addEventListener('load', ()=>{ navigator.serviceWorker.register('sw.js').catch(()=>{}); });
}""", "")

# ══════════════════════════ Phase 2 (after the prototype) ══════════════════════════

# ── 14. locked (finalized) pay cycles: frozen payslips replace the live calculation ──
rep("""function computeCycle(empNo){
  const emp = findStaff(empNo);
  const att = ATTENDANCE[empNo];""", """function computeCycle(empNo){
  const frozenSlip = env.data.PAYROLL.payslips[empNo];
  if(frozenSlip){
    const fe = findStaff(empNo);
    return {emp: Object.assign({}, fe, {netSalary: frozenSlip.summary.grossPay}), rows: frozenSlip.rows, summary: frozenSlip.summary, primaryShift: null, frozen: true};
  }
  const emp = findStaff(empNo);
  const att = ATTENDANCE[empNo];""")

rep("""  body.innerHTML = ''+
  (adminUnitFilter!=='ALL'?'<div class="badge teal" style="margin-bottom:12px;">Scoped to '+unitName(adminUnitFilter)+'</div>':'')+
  '<div class="stats">'+
    stat('Gross payroll', fmtMoney(gross))+""", """  body.innerHTML = ''+
  salaryLockBar()+
  (adminUnitFilter!=='ALL'?'<div class="badge teal" style="margin-bottom:12px;">Scoped to '+unitName(adminUnitFilter)+'</div>':'')+
  '<div class="stats">'+
    stat('Gross payroll', fmtMoney(gross))+""")
rep(""" Export to bank/PDF formats is a Lovable build-phase item.</div>';
  body.querySelectorAll('[data-payslip]').forEach(btn=> btn.onclick = ()=> openDrilldown(btn.dataset.payslip));
}""", """ Once the cycle is complete and checked, <b>Finalize cycle</b> locks every payslip (later attendance, leave or settings edits no longer change it) and unlocks the bank salary file.</div>';
  body.querySelectorAll('[data-payslip]').forEach(btn=> btn.onclick = ()=> openDrilldown(btn.dataset.payslip));
  wireSalaryLock();
}

function salaryLockBar(){
  const run = env.data.PAYROLL.run;
  const isAdmin = currentAdminAccount && currentAdminAccount.role==='admin';
  const box = 'border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--surface);';
  if(run){
    return '<div class="emp-toolbar" style="'+box+'">'+
      '<div><span class="badge teal">Finalized</span> <span class="hint" style="margin-left:6px;">'+CYCLE_LABEL_JS+' locked on '+fmtDate(String(run.finalized_at).slice(0,10))+(run.finalized_by?' by '+run.finalized_by:'')+'. Payslips are frozen — attendance, leave or settings edits no longer change this cycle.</span></div>'+
      '<div style="display:flex;gap:8px;flex-wrap:wrap;">'+
        '<button class="btn sm" id="bankFileBtn">Bank salary file (CSV)</button>'+
        (isAdmin ? '<button class="iconbtn danger" id="reopenCycleBtn">Reopen cycle</button>' : '')+
      '</div>'+
    '</div>';
  }
  return '<div class="emp-toolbar" style="'+box+'">'+
    '<div><span class="badge amber">Live — not finalized</span> <span class="hint" style="margin-left:6px;">Figures recalculate as attendance, leave and settings change. Finalize once the cycle is complete and checked.</span></div>'+
    (isAdmin ? '<button class="btn sm" id="finalizeCycleBtn">Finalize cycle</button>' : '')+
  '</div>';
}
function wireSalaryLock(){
  const fin = document.getElementById('finalizeCycleBtn');
  if(fin) fin.onclick = async ()=>{
    if(!env.cycle.complete && !confirm('The pay cycle '+CYCLE_LABEL_JS+' has not ended yet. Finalize it anyway?')) return;
    if(!confirm('Finalize '+CYCLE_LABEL_JS+' for all '+STAFF.length+' staff?\\n\\nEvery payslip is frozen at today\\'s figures. You can reopen the cycle later if a correction is needed.')) return;
    fin.disabled = true; fin.textContent = 'Finalizing…';
    const results = STAFF.map(s=>computeCycle(s.empNo)).filter(r=>r && r.emp && r.summary)
      .map(r=>({emp:{empNo:r.emp.empNo, name:r.emp.name, unitCode:r.emp.unitCode}, summary:r.summary, rows:r.rows}));
    try{ await env.finalizeCycle(results, currentAdminAccount.name); }
    catch(e){ alert('Could not finalize: '+((e && e.message) || e)); }
    renderAdmin();
  };
  const reo = document.getElementById('reopenCycleBtn');
  if(reo) reo.onclick = async ()=>{
    if(!confirm('Reopen '+CYCLE_LABEL_JS+'? Frozen payslips are discarded and figures go back to live calculation.')) return;
    try{ await env.reopenCycle(); }
    catch(e){ alert('Could not reopen: '+((e && e.message) || e)); }
    renderAdmin();
  };
  const bank = document.getElementById('bankFileBtn');
  if(bank) bank.onclick = exportBankFile;
}
function exportBankFile(){
  const rows = STAFF.map(s=>({s, r:computeCycle(s.empNo)})).filter(x=>x.r && x.r.summary && x.r.summary.finalNet>0.5);
  const missing = rows.filter(x=>!x.s.bankAccountNo || !x.s.bankIfsc);
  if(missing.length && !confirm(missing.length+' staff have no bank account / IFSC yet (Staff Master → Details): '+missing.slice(0,6).map(x=>x.s.name).join(', ')+(missing.length>6?'…':'')+'\\n\\nThey will be listed with blank account details. Continue?')) return;
  const narration = 'Salary '+CYCLE_LABEL_JS;
  const total = rows.reduce((s,x)=>s+Math.round(x.r.summary.finalNet),0);
  const headers = ['Sr No','Staff Code','Beneficiary Name','Account Number','IFSC','Bank','Amount (Rs)','Narration'];
  const body = rows.map((x,i)=>[i+1, x.s.empNo, x.s.bankAccountName || x.s.name, x.s.bankAccountNo||'', (x.s.bankIfsc||'').toUpperCase(), x.s.bankName||'', Math.round(x.r.summary.finalNet), narration]);
  body.push(['','','TOTAL','','','',total,'']);
  exportCSV('bank_salary_'+env.cycle.key+'.csv', headers, body);
}""")

# locked cycle: shift changes and imports can't alter a finalized cycle
rep("""    btn.onclick = ()=>{
      const emp = btn.dataset.emp, date = btn.dataset.date;
      const rec = ATTENDANCE[emp].records.find(r=>r.date===date);""", """    btn.onclick = ()=>{
      if(env.data.PAYROLL.run){ alert('This pay cycle is finalized. Reopen it on the Salary tab to change shifts.'); return; }
      const emp = btn.dataset.emp, date = btn.dataset.date;
      const rec = ATTENDANCE[emp].records.find(r=>r.date===date);""")
rep("""  document.getElementById('attImportBtn').onclick = openAttendanceImportModal;""",
    """  document.getElementById('attImportBtn').onclick = ()=>{
    if(env.data.PAYROLL.run && !confirm('This pay cycle is finalized — imported punches will be saved but won\\'t change its frozen payslips unless you reopen the cycle on the Salary tab. Continue?')) return;
    openAttendanceImportModal();
  };""")

# frozen cycles: every salary column reads the engine result (gross at finalization), not today's Staff Master value
rep("  const gross = rows.reduce((s,x)=>s+x.e.netSalary,0);", "  const gross = rows.reduce((s,x)=>s+x.r.summary.grossPay,0);")
rep("fmtMoney(e.netSalary)", "fmtMoney(r.summary.grossPay)", 4)
rep("unitName(e.unitCode),e.netSalary,r.summary.totalDeduction", "unitName(e.unitCode),r.summary.grossPay,r.summary.totalDeduction")
rep("[e.empNo,e.name,e.netSalary,s.pfDeduction", "[e.empNo,e.name,s.grossPay,s.pfDeduction")

# ── 15. direct .xls / .xlsx import from the biometric device software ──
rep_re(r"      ' Browsers can\\'t open the original binary \.xls file directly.*?convert it automatically\.'\+\n",
       "      ' Upload the <b>.xls / .xlsx</b> file straight from the device software, or a CSV / text export, or paste the report below.'+\n")
rep("""      '<div class="form-row"><label>Upload a .csv / .txt file</label><input type="file" id="attImportFile" accept=".csv,.txt,.tsv"></div>'+""",
    """      '<div class="form-row"><label>Upload the device export (.xls / .xlsx / .csv / .txt)</label><input type="file" id="attImportFile" accept=".xls,.xlsx,.csv,.txt,.tsv"></div>'+""")
rep("""    const f = e.target.files[0]; if(!f) return;
    const reader = new FileReader();
    reader.onload = ()=>{ document.getElementById('attImportText').value = reader.result; };
    reader.readAsText(f);""", """    const f = e.target.files[0]; if(!f) return;
    if(/\\.xlsx?$/i.test(f.name)){
      const ta = document.getElementById('attImportText');
      ta.value = 'Reading '+f.name+'…';
      env.excelToCsv(f).then(csv=>{ ta.value = csv; document.getElementById('attImportParseBtn').click(); })
        .catch(err=>{ ta.value = ''; alert('Could not read '+f.name+': '+((err && err.message) || err)); });
      return;
    }
    const reader = new FileReader();
    reader.onload = ()=>{ document.getElementById('attImportText').value = reader.result; };
    reader.readAsText(f);""")

# ── 16. bank details on the staff record (for the salary bank file) ──
rep("""      '<button class="btn" style="width:100%;" id="sdSubmit">Save</button>'+""",
    """      '<div class="section-title">Bank details (salary transfer)</div>'+
      '<div class="form-grid">'+
        '<div class="form-row"><label>Account holder name</label><input id="sdBankHolder" value="'+escapeAttr(e.bankAccountName||'')+'" placeholder="'+escapeAttr(e.name)+'"></div>'+
        '<div class="form-row"><label>Account number</label><input id="sdBankAcc" class="mono" inputmode="numeric" value="'+escapeAttr(e.bankAccountNo||'')+'"></div>'+
      '</div>'+
      '<div class="form-grid">'+
        '<div class="form-row"><label>IFSC</label><input id="sdBankIfsc" class="mono" value="'+escapeAttr(e.bankIfsc||'')+'" placeholder="e.g. SBIN0001234"></div>'+
        '<div class="form-row"><label>Bank</label><input id="sdBankName" value="'+escapeAttr(e.bankName||'')+'"></div>'+
      '</div>'+
      '<div class="error-text" id="sdError"></div>'+
      '<button class="btn" style="width:100%;" id="sdSubmit">Save</button>'+""")
rep("""    e.otherDeduction = parseFloat(document.getElementById('sdOtherDed').value) || 0;""",
    """    const ifsc = document.getElementById('sdBankIfsc').value.trim().toUpperCase();
    const acc = document.getElementById('sdBankAcc').value.replace(/\\s/g,'');
    if(ifsc && !/^[A-Z]{4}0[A-Z0-9]{6}$/.test(ifsc)){ document.getElementById('sdError').textContent = 'IFSC should look like SBIN0001234 (11 characters).'; return; }
    if(acc && !/^\\d{6,18}$/.test(acc)){ document.getElementById('sdError').textContent = 'Account number should be 6–18 digits.'; return; }
    e.bankAccountName = document.getElementById('sdBankHolder').value.trim();
    e.bankAccountNo = acc;
    e.bankIfsc = ifsc;
    e.bankName = document.getElementById('sdBankName').value.trim();
    e.otherDeduction = parseFloat(document.getElementById('sdOtherDed').value) || 0;""")

# ── 17. month-on-month trend on the admin Overview ──
rep("""      return '<div title="'+escapeAttr(s.label+': '+(s.value==null?'no data':s.value+(opts.suffix||'')))+'" style="flex:0 0 auto;width:8px;""",
    """      return '<div title="'+escapeAttr(s.label+': '+(s.value==null?'no data':s.value+(opts.suffix||'')))+'" style="flex:0 0 auto;width:'+(opts.barWidth||8)+'px;""")
rep("""    '<div class="footnote">Attendance % and payroll figures are for the current single loaded pay cycle; once real cycle history accumulates in the Lovable build, these can trend across months instead of showing one cycle\\'s breakdown.</div>';
}""", """    '<div class="section-title" style="margin-top:16px;">Month-on-month trend (last 6 pay cycles, all units)</div>'+
    '<div id="trendBox"><div class="note" style="padding:8px 0;">Loading trend…</div></div>'+
    '<div class="footnote">Payroll figures in the trend come from finalized cycles (Salary → Finalize cycle); the current cycle shows its live figures until it is finalized. Attendance % = present days ÷ working days on record (weekly offs and holidays excluded).</div>';
  renderTrendBox(adminUnitFilter==='ALL' ? {
    lateDays: cycles.reduce((s,c)=>s+c.summary.lateDays,0), gross: grossTotal, lop: lopTotal,
    statutory: statTotal, otPay: otTotal, net: netTotal } : null);
}

function renderTrendBox(live){
  env.trends(6).then(list=>{
    const box = document.getElementById('trendBox'); if(!box) return;
    list.forEach(t=>{ if(live && t.cycle.key===env.cycle.key && !t.finalized) Object.assign(t, live, {live:true}); });
    const money = v=> v==null ? '—' : fmtMoney(v);
    box.innerHTML = ''+
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;" class="stack-mobile">'+
        '<div><div class="hint" style="margin-bottom:4px;">Attendance %</div>'+miniBarChart(list.map(t=>({label:t.cycle.label, value:t.attendancePct})),{suffix:'%',max:100,barWidth:32})+'</div>'+
        '<div><div class="hint" style="margin-bottom:4px;">Net payable</div>'+miniBarChart(list.map(t=>({label:t.cycle.label, value:t.net==null?null:Math.round(t.net)})),{color:'var(--amber)',barWidth:32})+'</div>'+
      '</div>'+
      '<div class="tbl-scroll" style="margin-top:10px;"><table class="narrow"><thead><tr><th>Pay cycle</th><th>Attendance %</th><th>Late instances</th><th>Gross</th><th>Lateness / LOP</th><th>Statutory</th><th>OT</th><th>Net payable</th><th>Status</th></tr></thead><tbody>'+
      list.slice().reverse().map(t=>'<tr><td class="mono">'+t.cycle.label+'</td>'+
        '<td class="mono">'+(t.attendancePct==null?'—':t.attendancePct+'%')+'</td>'+
        '<td class="mono">'+(t.lateDays==null?'—':t.lateDays)+'</td>'+
        '<td class="mono">'+money(t.gross)+'</td><td class="mono">'+money(t.lop)+'</td><td class="mono">'+money(t.statutory)+'</td>'+
        '<td class="mono">'+money(t.otPay)+'</td><td class="mono">'+money(t.net)+'</td>'+
        '<td>'+(t.finalized?'<span class="badge teal">Finalized</span>':(t.live?'<span class="badge amber">Live</span>':'<span class="hint">—</span>'))+'</td></tr>').join('')+
      '</tbody></table></div>';
  }).catch(()=>{ const box = document.getElementById('trendBox'); if(box) box.innerHTML = '<div class="note" style="padding:8px 0;">Trend not available right now.</div>'; });
}""")

# ── 18. biometric exports: "Not Present" is absent (was matched as present), device "Leave" = CL ──
rep("""  if(/present/i.test(s)) return 'P';
  if(/weekly\s*off|week\s*off/i.test(s)) return 'WO';""", """  if(/not\s*present|absent/i.test(s)) return 'A';
  if(/present/i.test(s)) return 'P';
  if(/weekly\s*off|week\s*off/i.test(s)) return 'WO';""")
rep("""  if(/\\bcl\\b|casual\s*leave/i.test(s)) return 'CL';""", """  if(/\\bcl\\b|casual\s*leave|\\bleave\\b/i.test(s)) return 'CL';""")
# a "present" day with no punch time must not produce NaN lateness
rep("function toMin(hhmm){ const [h,m]=hhmm.split(':').map(Number); return h*60+m; }",
    "function toMin(hhmm){ const [h,m]=String(hhmm||'').split(':').map(Number); return (h||0)*60+(m||0); }")
# only the selected pay cycle's days count (imports may bring in days from other cycles)
rep("""  if(!emp || !att) return null;
  const records = att.records;""", """  if(!emp || !att) return null;
  const records = att.records.filter(r=> r.date>=env.cycle.start && r.date<=env.cycle.end);""")
rep("""  return [...s].sort();
}
function monthsAvailable(){""", """  return [...s].filter(d=> d>=env.cycle.start && d<=env.cycle.end).sort();
}
function monthsAvailable(){""")
# after an import: save, then reload the selected cycle so figures are exact
rep("""  alert('Import complete: '+added+' new record(s) added, '+updated+' existing record(s) updated.');
  renderAdminLedger();""", """  alert('Import complete: '+added+' new record(s) added, '+updated+' existing record(s) updated.');
  renderAdminLedger();
  env.afterImport();""")

# ── 19. full staff names everywhere; wider selects in Staff Master ──
rep("""      '<div style="width:130px;font-size:12px;color:var(--slate);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">'+i.label+'</div>'+""",
    """      '<div style="min-width:130px;max-width:240px;font-size:12px;color:var(--slate);">'+i.label+'</div>'+""")

# ── 20. Staff Master: select staff and set the reporting manager in bulk ──
rep("""  '<div class="tbl-scroll"><table><thead><tr><th>Staff Ref</th><th>Code / Login ID</th><th>Name</th>""",
    """  bulkManagerBar()+
  '<div class="staff-master-top-scroll" aria-label="Staff table horizontal scroll"><div></div></div>'+ 
  '<div class="tbl-scroll staff-master-scroll"><table class="staff-master"><thead><tr><th><input type="checkbox" id="staffSelAll" title="Select all shown"'+(filtered.length && filtered.every(e=>staffSel.has(e.empNo))?' checked':'')+'></th><th>Staff Ref</th><th>Code / Login ID</th><th>Name</th>""")
rep("""    '<tr data-id="'+e.empNo+'">'+
      '<td class="mono hint">'+e.dbRef+'</td>'+""", """    '<tr data-id="'+e.empNo+'">'+
      '<td><input type="checkbox" class="staff-sel" data-emp="'+e.empNo+'"'+(staffSel.has(e.empNo)?' checked':'')+'></td>'+
      '<td class="mono hint">'+e.dbRef+'</td>'+""")
rep("""  document.getElementById('addStaffBtn').onclick = openAddStaffForm;""", """  const staffTopScroll = body.querySelector('.staff-master-top-scroll');
  const staffTableScroll = body.querySelector('.staff-master-scroll');
  const staffTable = body.querySelector('table.staff-master');
  if(staffTopScroll && staffTableScroll && staffTable){
    const topScrollInner = staffTopScroll.firstElementChild;
    const sizeTopScroll = ()=>{ if(topScrollInner) topScrollInner.style.width = staffTable.scrollWidth+'px'; };
    sizeTopScroll();
    staffTopScroll.addEventListener('scroll', ()=>{ staffTableScroll.scrollLeft = staffTopScroll.scrollLeft; });
    staffTableScroll.addEventListener('scroll', ()=>{ staffTopScroll.scrollLeft = staffTableScroll.scrollLeft; });
    if(typeof ResizeObserver !== 'undefined') new ResizeObserver(sizeTopScroll).observe(staffTable);
  }
  document.getElementById('addStaffBtn').onclick = openAddStaffForm;
  wireBulkManager(filtered);""")
rep("""function openStaffDetailsModal(empNo){""", """let staffSel = new Set();
function bulkManagerBar(){
  const managers = STAFF.filter(m=>m.role==='Manager');
  return '<div class="emp-toolbar" style="border:1px solid var(--line);border-radius:10px;padding:8px 12px;background:var(--surface);">'+
    '<div class="hint" style="margin:0;"><b id="staffSelCount">'+staffSel.size+'</b> selected &middot; tick staff below (or the header box for everyone shown), then set their Reporting Manager in one go.</div>'+
    '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">'+
      '<select class="search" id="bulkMgrSel" style="min-width:200px;">'+
        '<option value="__">Set reporting manager…</option>'+
        '<option value="">— none (Administrator approves) —</option>'+
        managers.map(m=>'<option value="'+m.empNo+'">'+m.name+' ('+m.empNo+')</option>').join('')+
      '</select>'+
      '<button class="btn sm" id="bulkMgrApply">Apply to selected</button>'+
      '<button class="iconbtn" id="bulkMgrClear">Clear selection</button>'+
    '</div>'+
  '</div>';
}
function wireBulkManager(filtered){
  const count = ()=>{ const c = document.getElementById('staffSelCount'); if(c) c.textContent = staffSel.size; };
  document.querySelectorAll('.staff-sel').forEach(cb=> cb.onchange = ()=>{ cb.checked ? staffSel.add(cb.dataset.emp) : staffSel.delete(cb.dataset.emp); count(); });
  const all = document.getElementById('staffSelAll');
  if(all) all.onchange = ()=>{ filtered.forEach(e=> all.checked ? staffSel.add(e.empNo) : staffSel.delete(e.empNo)); renderAdminStaff(); };
  document.getElementById('bulkMgrClear').onclick = ()=>{ staffSel.clear(); renderAdminStaff(); };
  document.getElementById('bulkMgrApply').onclick = ()=>{
    const v = document.getElementById('bulkMgrSel').value;
    if(v==='__'){ alert('Choose a reporting manager first.'); return; }
    if(!staffSel.size){ alert('Tick at least one staff member.'); return; }
    let n = 0;
    staffSel.forEach(id=>{ const s = findStaff(id); if(s && s.empNo!==v){ s.reportingManager = v; n++; } });
    const who = v ? (findStaff(v)||{}).name : 'none';
    staffSel.clear();
    renderAdminStaff();
    alert('Reporting Manager set to '+who+' for '+n+' staff.');
  };
}

function openStaffDetailsModal(empNo){""")

# ── 21. import: staff not yet in Staff Master → ask only which unit they belong to, then add them ──
rep("""  const result = {records:[], unmatchedCodes:new Set(), warnings:[], format:null};""",
    """  const result = {records:[], unmatchedCodes:new Set(), warnings:[], format:null, names:{}};""")
rep("""        const code = cells[1];
        if(!code) continue;
        const punches = (cells[7]||'').split(',').map(p=>p.trim()).filter(Boolean);""",
    """        const code = cells[1];
        if(!code) continue;
        if(cells[3]) result.names[code] = cells[3];
        const punches = (cells[7]||'').split(',').map(p=>p.trim()).filter(Boolean);""")
rep("""      if(/^Employee\\s*Code:?$/i.test(cells[1]||'')){ curCode = cells[3] || null; continue; }""",
    """      if(/^Employee\\s*Code:?$/i.test(cells[1]||'')){
        curCode = cells[3] || null;
        const ni = cells.findIndex(c=>/^Employee\\s*Name/i.test(c));
        const nm = ni>=0 ? cells.slice(ni+1).find(c=>c) : '';
        if(curCode && nm) result.names[curCode] = nm;
        continue;
      }""")
rep("""    const cCode = idx(/emp.*code|^code$/), cDate = idx(/date/),""",
    """    const cName = idx(/name/);
    const cCode = idx(/emp.*code|^code$/), cDate = idx(/date/),""")
rep("""        const code = cells[cCode]; if(!code) continue;
        const dateRaw = cells[cDate];""", """        const code = cells[cCode]; if(!code) continue;
        if(cName>=0 && cells[cName]) result.names[code] = cells[cName];
        const dateRaw = cells[cDate];""")
rep("""  const knownCodes = new Set(STAFF.map(s=>s.empNo));
  result.records.forEach(r=>{ if(!knownCodes.has(r.empNo)) result.unmatchedCodes.add(r.empNo); });""",
    """  const biometricKey = value=> String(value ?? '').trim().toLowerCase().replace(/\\.0+$/,'');
  const staffByBiometric = new Map(STAFF.map(s=>[biometricKey(s.empNo),s]));
  result.records.forEach(r=>{
    const importedCode = String(r.empNo ?? '').trim();
    const existing = staffByBiometric.get(biometricKey(importedCode));
    if(existing){
      r.empNo = existing.empNo;
      return;
    }
    r.empNo = importedCode;
    if(result.names[importedCode]===undefined && result.names[String(importedCode).replace(/\\.0+$/,'')]!==undefined){
      result.names[importedCode] = result.names[String(importedCode).replace(/\\.0+$/,'')];
    }
    result.unmatchedCodes.add(importedCode);
  });""")

rep("""    (parsed.unmatchedCodes.size ? '<div class="footnote" style="color:var(--rose);">Unrecognized employee code(s) — will be skipped: '+Array.from(parsed.unmatchedCodes).join(', ')+'</div>' : '')+""",
    """    newStaffPanel(parsed)+""")
rep("""    (matched.length ? '<button class="btn" style="margin-top:10px;" id="attImportCommitBtn">Import '+matched.length+' record(s)</button>' : '');
  if(matched.length) document.getElementById('attImportCommitBtn').onclick = ()=> commitAttendanceImport(matched);
}""", """    '<div class="error-text" id="attImportError"></div>'+
    '<button class="btn" style="margin-top:10px;" id="attImportCommitBtn">Import</button>';
  wireNewStaffPanel(parsed);
}

 /* New staff found in an import: default master fields can be changed in bulk or per row.
    Existing staff keep their unit — transfers are made in Staff Master (Unit column),
    which records the transfer history. */
function cleanImportedName(n, code){
  n = String(n||'').replace(/[\\u0000-\\u001f\\u007f]/g,' ').replace(/\\s+/g,' ').trim().slice(0,100);
  if(!n || n===code) return '';
  return n.replace(/^(mr|mrs|ms|miss|mst)\\.?\\s+/i,'').trim().toUpperCase();
}
function newStaffPanel(parsed){
  const suspendedCodes = new Set((env.data.SUSPENDED_STAFF||[]).map(s=>s.empNo));
  const codes = Array.from(parsed.unmatchedCodes).filter(c=>!suspendedCodes.has(c));
  const skippedSuspended = Array.from(parsed.unmatchedCodes).filter(c=>suspendedCodes.has(c));
  const note = skippedSuspended.length ? '<div class="footnote">Suspended staff in this file — skipped (reactivate them in Staff Master to include): '+skippedSuspended.join(', ')+'</div>' : '';
  if(!codes.length) return note;
  const act = (list)=> list.filter(x=>!x.suspended);
  const need = [];
  if(!act(UNITS).length) need.push('a Unit');
  if(!act(DEPARTMENTS).length) need.push('a Department');
  if(!act(DESIGNATIONS).length) need.push('a Designation');
  if(!act(SHIFT_MASTER).length) need.push('a Shift type (Shift Master)');
  const head = '<div class="section-title" style="margin-top:14px;">'+(STAFF.length===0?'First import — staff found in this file':'New staff found in this file')+' ('+codes.length+')</div>';
  if(need.length){
    return note+head+'<div class="error-text" style="margin-bottom:8px;">To add these staff, first create at least '+need.join(', ')+' in Masters / Shift Master. Until then only staff already in Staff Master are imported.</div>'+
      '<div class="hint">'+codes.map(c=>c+' '+cleanImportedName(parsed.names[c], c)).join(' · ')+'</div>';
  }
  const defaultCode = (list, name)=> (act(list).find(x=>x.name.trim().toLowerCase()===name.toLowerCase())||{}).code || '';
  const defaults = {
    unit: defaultCode(UNITS,'UNIT 1'), dept: defaultCode(DEPARTMENTS,'Front Office'),
    desg: defaultCode(DESIGNATIONS,'Front Office Executive'), shift: defaultCode(SHIFT_MASTER,'General Shift')
  };
  const opt = (list, lbl, selected='')=> '<option value="">'+lbl+'</option>'+act(list).map(x=>'<option value="'+x.code+'"'+(x.code===selected?' selected':'')+'>'+escapeHTML(x.name)+'</option>').join('');
   const mgrOpts = '<option value="">— none —</option>'+STAFF.filter(m=>m.role==='Manager').map(m=>'<option value="'+escapeAttr(m.empNo)+'">'+escapeHTML(m.name)+' ('+escapeHTML(m.empNo)+')</option>').join('');
   const bulkField = (label, field, options)=> '<label class="ns-bulk-field"><span>'+label+'</span><select data-f="'+field+'" class="ns-bulk">'+options+'</select></label>';
   const bulk = '<div class="ns-bulk-panel"><div class="section-title">Fill all new staff</div><div class="ns-bulk-grid">'+
     bulkField('Unit','unit',opt(UNITS,'Select unit…',defaults.unit))+
     bulkField('Department','dept',opt(DEPARTMENTS,'Select department…',defaults.dept))+
     bulkField('Designation','desg',opt(DESIGNATIONS,'Select designation…',defaults.desg))+
     bulkField('Shift','shift',opt(SHIFT_MASTER.filter(sm=>!sm.allowedDesignations||!sm.allowedDesignations.length),'Select shift…',defaults.shift))+
     bulkField('Role','role','<option>Staff</option><option>Manager</option>')+
     bulkField('Reporting Manager','mgr',mgrOpts)+
     '</div><button type="button" class="btn sm" id="attApplyAllBtn">Apply to all selected staff</button></div>';
  return note+head+
   '<div class="hint" style="margin-bottom:8px;">New staff with a name and code are added using Unit 1, Front Office, Front Office Executive, General Shift, Staff and no reporting manager. Gross salary starts at ₹0 until a manager updates Staff Master. You can change values below or untick a row to skip it.</div>'+
    bulk+
   '<div class="tbl-scroll" style="max-height:360px;"><table><thead><tr><th>Add</th><th>Staff Code</th><th>Name *</th><th>Unit *</th><th>Department *</th><th>Designation *</th><th>Shift *</th><th>Role</th><th>Reporting Manager</th><th>Gross salary ₹</th><th>Date of joining</th><th>CL / month</th><th>Perm. hrs / month</th></tr></thead><tbody>'+
  codes.map(code=>{
    const nm = cleanImportedName(parsed.names[code], code);
    return '<tr class="ns-row" data-code="'+escapeAttr(code)+'">'+
      '<td><input type="checkbox" class="ns-inc" checked></td>'+
      '<td class="mono">'+code+'</td>'+
      '<td>'+(nm ? '<span class="ns-name-fixed">'+escapeHTML(nm)+'</span><input type="hidden" class="ns-name" value="'+escapeAttr(nm)+'">'
                 : '<input class="editable ns-name" maxlength="100" style="min-width:170px;" placeholder="Name not in file — type it">')+'</td>'+
       '<td><select class="editable ns-unit" style="min-width:150px;">'+opt(UNITS,'Select…',defaults.unit)+'</select></td>'+
       '<td><select class="editable ns-dept" style="min-width:150px;">'+opt(DEPARTMENTS,'Select…',defaults.dept)+'</select></td>'+
       '<td><select class="editable ns-desg" style="min-width:140px;">'+opt(DESIGNATIONS,'Select…',defaults.desg)+'</select></td>'+
       '<td><select class="editable ns-shift" style="min-width:140px;">'+opt(SHIFT_MASTER.filter(sm=>!sm.allowedDesignations||!sm.allowedDesignations.length),'Select…',defaults.shift)+'</select></td>'+
      '<td><select class="editable ns-role" style="min-width:120px;"><option>Staff</option><option>Manager</option></select></td>'+
      '<td><select class="editable ns-mgr" style="min-width:150px;">'+mgrOpts+'</select></td>'+
       '<td><input class="editable mono ns-gross" type="number" min="0" value="0" style="width:100px;"></td>'+
      '<td><input class="editable mono ns-doj" type="date"></td>'+
      '<td><input class="editable mono ns-cl" type="number" min="0" step="0.5" style="width:60px;" value="'+DEFAULT_MONTHLY_CL+'"></td>'+
      '<td><input class="editable mono ns-perm" type="number" min="0" step="0.5" style="width:60px;" value="'+(DEFAULT_MONTHLY_PERMISSION_MIN/60)+'"></td>'+
    '</tr>';
  }).join('')+
  '</tbody></table></div>';
}
function wireNewStaffPanel(parsed){
  const btn = document.getElementById('attImportCommitBtn');
  const rows = ()=> Array.from(document.querySelectorAll('#attImportPreview .ns-row'));
  const label = ()=>{
    const add = rows().filter(r=>r.querySelector('.ns-inc').checked);
    const addSet = new Set(add.map(r=>r.dataset.code));
    const n = parsed.records.filter(r=>findStaff(r.empNo) || addSet.has(r.empNo)).length;
    btn.textContent = 'Import '+n+' record(s)'+(add.length ? ' + add '+add.length+' new staff' : '');
    btn.disabled = n===0;
  };
   const cls = {unit:'.ns-unit', dept:'.ns-dept', desg:'.ns-desg', shift:'.ns-shift', role:'.ns-role', mgr:'.ns-mgr'};
   const applyAll = document.getElementById('attApplyAllBtn');
   if(applyAll) applyAll.onclick = ()=>{
     const fields = Array.from(document.querySelectorAll('#attImportPreview .ns-bulk'));
     rows().filter(r=>r.querySelector('.ns-inc').checked).forEach(r=>{
       fields.forEach(el=>{
         const target = r.querySelector(cls[el.dataset.f]);
         if(target && (el.value || el.dataset.f==='mgr')) target.value = el.value;
       });
     });
   };
  rows().forEach(r=>{
    r.querySelector('.ns-inc').onchange = label;
    r.querySelectorAll('input,select').forEach(field=> field.addEventListener('change', ()=>{
      r.style.outline = '';
      field.style.borderColor = '';
    }));
  });
  label();
  btn.onclick = ()=>{
    const err = document.getElementById('attImportError');
    const add = rows().filter(r=>r.querySelector('.ns-inc').checked);
    const v = (r, c)=> (r.querySelector(c) ? r.querySelector(c).value.trim() : '');
    const importedName = r=> cleanImportedName(v(r,'.ns-name') || parsed.names[r.dataset.code], r.dataset.code);
    const required = [
      {label:'Name', selector:'.ns-name', missing:r=>!importedName(r)},
      {label:'Unit', selector:'.ns-unit', missing:r=>!v(r,'.ns-unit')},
      {label:'Department', selector:'.ns-dept', missing:r=>!v(r,'.ns-dept')},
      {label:'Designation', selector:'.ns-desg', missing:r=>!v(r,'.ns-desg')},
      {label:'Shift', selector:'.ns-shift', missing:r=>!v(r,'.ns-shift')},
       {label:'Gross salary', selector:'.ns-gross', missing:r=>v(r,'.ns-gross')!=='' && !(parseFloat(v(r,'.ns-gross'))>=0)},
    ];
    rows().forEach(r=>{
      r.style.outline = '';
      required.forEach(f=>{ const field=r.querySelector(f.selector); if(field) field.style.borderColor=''; });
    });
    const invalid = add.map(r=>({r, missing:required.filter(f=>f.missing(r))})).filter(x=>x.missing.length);
    if(invalid.length){
      invalid.forEach(x=>{
        x.r.style.outline = '2px solid var(--rose)';
        x.missing.forEach(f=>{ const field=x.r.querySelector(f.selector); if(field) field.style.borderColor='var(--rose)'; });
      });
      const details = invalid.slice(0,8).map(x=>x.r.dataset.code+': '+x.missing.map(f=>f.label).join(', ')).join(' · ');
      err.textContent = 'Complete the highlighted fields — '+details+(invalid.length>8?' · +'+(invalid.length-8)+' more':'')+'. You can untick staff who should not be added.';
      return;
    }
    err.textContent = '';
    const today = todayISO();
    add.forEach(r=>{
      const code = r.dataset.code;
      if(findStaff(code)) return;
      const unitCode = v(r,'.ns-unit'), gross = parseFloat(v(r,'.ns-gross'))||0;
      STAFF.push({
        dbRef: nextStaffRef(), empNo: code, name: importedName(r), role: v(r,'.ns-role') || 'Staff',
        reportingManager: v(r,'.ns-mgr'), designation: v(r,'.ns-desg'), department: v(r,'.ns-dept'), unitCode,
        shiftCode: v(r,'.ns-shift'), netSalary: gross,
        monthlyCL: v(r,'.ns-cl')==='' ? DEFAULT_MONTHLY_CL : (parseFloat(v(r,'.ns-cl'))||0),
        monthlyPermissionHours: v(r,'.ns-perm')==='' ? DEFAULT_MONTHLY_PERMISSION_MIN/60 : (parseFloat(v(r,'.ns-perm'))||0),
        phone: '', email: '', doj: v(r,'.ns-doj'), dob: '', address: '', otEligible: false, pfApplicable: false,
        esiApplicable: false, otherDeduction: 0,
        username: code, password: code, active: true,
        unitHistory: [{unitCode, effectiveFrom: today, note: 'Added from attendance import'}],
      });
      if(!ATTENDANCE[code]) ATTENDANCE[code] = {primaryShift: v(r,'.ns-shift') || null, records: []};
    });
    const records = parsed.records.filter(r=>findStaff(r.empNo));
    if(add.length) alert(add.length+' new staff added to Staff Master. Their first password is their Staff Code — use "Create missing logins" in Staff Master to give them sign-in accounts.');
    commitAttendanceImport(records);
  };
}""")

# ── 22. staff with no attendance in the selected cycle: no pay figures (blank on Salary, excluded from totals) ──
rep("""  const records = att.records.filter(r=> r.date>=env.cycle.start && r.date<=env.cycle.end);""",
    """  const records = att.records.filter(r=> r.date>=env.cycle.start && r.date<=env.cycle.end);
  if(!records.length){
    const mPerm = staffMonthlyPermissionMin(emp), mCL = staffMonthlyCL(emp);
    return {emp, rows: [], primaryShift: att.primaryShift, noAttendance: true, summary: {
      perDay:0, perMinute:0, grossPay:0, monthlyPermissionMin:mPerm, monthlyCL:mCL,
      permissionRemaining:mPerm, permissionUsed:0, clRemaining:mCL, clUsed:0, totalDeduction:0,
      pfDeduction:0, esiDeduction:0, ptDeduction:0, otherDeduction:0, statutoryDeduction:0,
      otMinutesTotal:0, otPay:0, finalNet:0, presentDays:0, lateDays:0, woDays:0, holidayDays:0,
      clDays:0, absentDays:0, cycleLen:0 }};
  }""")
rep("""  (adminUnitFilter!=='ALL'?'<div class="badge teal" style="margin-bottom:12px;">Scoped to '+unitName(adminUnitFilter)+'</div>':'')+
  '<div class="stats">'+
    stat('Gross payroll', fmtMoney(gross))+""", """  (adminUnitFilter!=='ALL'?'<div class="badge teal" style="margin-bottom:12px;">Scoped to '+unitName(adminUnitFilter)+'</div>':'')+
  (rows.some(x=>x.r.noAttendance) ? '<div class="hint" style="margin-bottom:10px;">'+rows.filter(x=>x.r.noAttendance).length+' staff have no attendance in this pay cycle yet — shown blank and left out of the totals until their attendance is imported.</div>' : '')+
  '<div class="stats">'+
    stat('Gross payroll', fmtMoney(gross))+""")
rep("""  rows.map(({e,r})=>(
    '<tr><td class="mono">'+e.empNo+'</td><td>'+e.name+'</td><td>'+deptName(e.department)+'</td>'+""",
    """  rows.map(({e,r})=> r.noAttendance ? (
    '<tr class="row-wo"><td class="mono">'+e.empNo+'</td><td>'+e.name+'</td><td>'+deptName(e.department)+'</td>'+
    '<td colspan="5" class="hint">No attendance in this pay cycle</td><td></td></tr>'
  ) : (
    '<tr><td class="mono">'+e.empNo+'</td><td>'+e.name+'</td><td>'+deptName(e.department)+'</td>'+""")
# finalizing and the bank file skip staff with no attendance in the cycle
rep("""    const results = STAFF.map(s=>computeCycle(s.empNo)).filter(r=>r && r.emp && r.summary)""",
    """    const results = STAFF.map(s=>computeCycle(s.empNo)).filter(r=>r && r.emp && r.summary && !r.noAttendance)""")

rep("""  } else if(staffTab==='payslip'){
    const s = result.summary;""", """  } else if(staffTab==='payslip' && result.noAttendance){
    body.innerHTML = '<div class="card pad payslip"><div class="note">No attendance has been imported for you in this pay cycle ('+CYCLE_LABEL_JS+') yet, so there is no payslip to show. It appears here once your attendance is imported.</div></div>';
  } else if(staffTab==='payslip'){
    const s = result.summary;""")

# ── 23. masters are suspended, not removed; Staff Master name & code are read-only ──
rep("""function nextStaffRef(){ return nextMasterCode(STAFF.map(s=>({code:s.dbRef})), 'STF'); }""",
    """function nextStaffRef(){ return nextMasterCode(STAFF.concat(env.data.SUSPENDED_STAFF||[]).map(s=>({code:s.dbRef})), 'STF'); }
/* active master items for new choices — a suspended item stays visible only where it is already selected */
function activeOnly(list, keep){ return list.filter(x=>!x.suspended || (keep!==undefined && x.code===keep)); }
/* designation-restricted shifts (e.g. 4-Hour Break Shift): allowedDesignations null/empty = anyone;
   otherwise the staff member's designation code must be listed, or their role must be Admin when 'ADMIN' is listed */
function shiftAllowedFor(shift, emp){
  const ad = shift && shift.allowedDesignations;
  if(!ad || !ad.length) return true;
  if(!emp) return false;
  if(ad.includes(emp.designation)) return true;
  if(ad.includes('ADMIN') && (emp.role==='admin' || emp.role==='super_admin')) return true;
  return false;
}
function suspendBtn(attr, id, suspended){
  return '<button class="iconbtn'+(suspended?'':' danger')+'" '+attr+'="'+id+'">'+(suspended?'Reactivate':'Suspend')+'</button>';
}
function suspendedTag(x){ return x && x.suspended ? ' <span class="badge slate" style="padding:1px 6px;font-size:10px;">Suspended</span>' : ''; }""")
rep("function isHoliday(date){ return HOLIDAYS.some(h=>h.date===date); }",
    "function isHoliday(date){ return HOLIDAYS.some(h=>h.date===date && !h.suspended); }")
rep("function nextShiftCode(code){ const i = SHIFT_MASTER.findIndex(s=>s.code===code); return SHIFT_MASTER[(i+1)%SHIFT_MASTER.length].code; }",
    "function nextShiftCode(code, emp){ const list = activeOnly(SHIFT_MASTER).filter(s=>!emp || shiftAllowedFor(s, emp)); if(!list.length) return code; const i = list.findIndex(s=>s.code===code); return list[(i+1)%list.length].code; }")
rep("""  let best=SHIFT_MASTER[0], bd=Infinity;
  for(const s of SHIFT_MASTER){""", """  const pool = activeOnly(SHIFT_MASTER).length ? activeOnly(SHIFT_MASTER) : SHIFT_MASTER;
  let best=pool[0], bd=Infinity;
  for(const s of pool){""")
rep("""        HOLIDAYS.slice().sort((a,b)=>a.date.localeCompare(b.date)).map(""", """        HOLIDAYS.filter(h=>!h.suspended).sort((a,b)=>a.date.localeCompare(b.date)).map(""")

# designation-restricted shifts: planner cycles skip shifts the staff member isn't eligible for
rep("ROSTER[rosterKey(emp, date)] = nextShiftCode(current);",
    "ROSTER[rosterKey(emp, date)] = nextShiftCode(current, STAFF.find(x=>x.empNo===emp));")

# ── 23b. usability: search boxes keep focus while typing; wide tables drag-slide; planner legend shows every shift ──
rep("""function suspendedTag(x){ return x && x.suspended ? ' <span class="badge slate" style="padding:1px 6px;font-size:10px;">Suspended</span>' : ''; }""",
    """function suspendedTag(x){ return x && x.suspended ? ' <span class="badge slate" style="padding:1px 6px;font-size:10px;">Suspended</span>' : ''; }
/* keep the caret in a search box whose screen re-renders on every keystroke */
function refocusSearch(id){ const el = document.getElementById(id); if(el){ el.focus(); const v = el.value; try{ el.setSelectionRange(v.length, v.length); }catch(_){} } }
/* drag-to-slide on wide tables (drag the empty areas / header, not the inputs) */
(function(){
  let dragEl = null, startX = 0, startL = 0, moved = false;
  document.addEventListener('mousedown', e=>{
    const t = e.target.closest && e.target.closest('.tbl-scroll');
    if(t && !e.target.closest('input,select,textarea,button,a')){ dragEl = t; startX = e.clientX; startL = t.scrollLeft; moved = false; }
  });
  document.addEventListener('mousemove', e=>{
    if(!dragEl) return;
    const dx = e.clientX - startX;
    if(Math.abs(dx) > 3){ moved = true; dragEl.scrollLeft = startL - dx; e.preventDefault(); }
  });
  document.addEventListener('mouseup', ()=>{ dragEl = null; });
  document.addEventListener('click', e=>{ if(moved){ e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
})();""")
rep("document.getElementById('staffSearch').oninput = (e)=>{ staffQuery = e.target.value; renderAdminStaff(); };",
    "document.getElementById('staffSearch').oninput = (e)=>{ staffQuery = e.target.value; renderAdminStaff(); refocusSearch('staffSearch'); };")
rep("document.getElementById('plannerSearch').oninput = (e)=>{ plannerQuery = e.target.value; renderShiftPlanner(); };",
    "document.getElementById('plannerSearch').oninput = (e)=>{ plannerQuery = e.target.value; renderShiftPlanner(); refocusSearch('plannerSearch'); };")
# planner: colour every shift from Shift Master, and list them all in the legend
rep("const cls = {S1:'planner-g', S2:'planner-s', S3:'planner-n'}[sh.code] || 'planner-x';",
    "const cls = ['planner-g','planner-s','planner-n','planner-x'][Math.max(0, SHIFT_MASTER.findIndex(x=>x.code===sh.code)) % 4];")
rep("""      '<span class="planner-cell planner-g" style="pointer-events:none;">G</span> General &nbsp;'+
      '<span class="planner-cell planner-s" style="pointer-events:none;">S</span> Second &nbsp;'+
      '<span class="planner-cell planner-n" style="pointer-events:none;">N</span> Night'+""",
    """      activeOnly(SHIFT_MASTER).map((sm, i)=>'<span class="planner-cell '+['planner-g','planner-s','planner-n','planner-x'][i % 4]+'" style="pointer-events:none;">'+sm.letter+'</span> '+sm.name+' &nbsp;').join('')+""")
rep("Map each staff member to a shift on Staff Master — the Shift Planner can still override any individual date.</div>';",
    "Map each staff member to a shift on Staff Master — the Shift Planner can still override any individual date. Shifts marked 🔒 (like the 4-Hour Break Shift) can only be assigned to the designations allowed for that shift; the planner simply skips them for everyone else.</div>';")

# dropdowns: only active items (plus the one already selected)
rep("""        DESIGNATIONS.map(d=>'<option value="'+d.code+'" '+(e.designation===d.code?'selected':'')+'>'+d.name+'</option>').join('')+""",
    """        activeOnly(DESIGNATIONS, e.designation).map(d=>'<option value="'+d.code+'" '+(e.designation===d.code?'selected':'')+'>'+d.name+'</option>').join('')+""")
rep("""        DEPARTMENTS.map(d=>'<option value="'+d.code+'" '+(e.department===d.code?'selected':'')+'>'+d.name+'</option>').join('')+""",
    """        activeOnly(DEPARTMENTS, e.department).map(d=>'<option value="'+d.code+'" '+(e.department===d.code?'selected':'')+'>'+d.name+'</option>').join('')+""")
rep("""        UNITS.map(u=>'<option value="'+u.code+'" '+(e.unitCode===u.code?'selected':'')+'>'+u.name+'</option>').join('')+""",
    """        activeOnly(UNITS, e.unitCode).map(u=>'<option value="'+u.code+'" '+(e.unitCode===u.code?'selected':'')+'>'+u.name+'</option>').join('')+""")
rep("""        SHIFT_MASTER.map(sm=>'<option value="'+sm.code+'" '+(e.shiftCode===sm.code?'selected':'')+'>'+sm.name+'</option>').join('')+""",
    """        activeOnly(SHIFT_MASTER, e.shiftCode).filter(sm=>shiftAllowedFor(sm, e) || sm.code===e.shiftCode).map(sm=>'<option value="'+sm.code+'" '+(e.shiftCode===sm.code?'selected':'')+'>'+sm.name+(sm.allowedDesignations&&sm.allowedDesignations.length?' 🔒':'')+'</option>').join('')+""")
rep("""          DESIGNATIONS.map(d=>'<option value="'+d.code+'">'+d.name+'</option>').join('')+""",
    """          activeOnly(DESIGNATIONS).map(d=>'<option value="'+d.code+'">'+d.name+'</option>').join('')+""")
rep("""          DEPARTMENTS.map(d=>'<option value="'+d.code+'">'+d.name+'</option>').join('')+""",
    """          activeOnly(DEPARTMENTS).map(d=>'<option value="'+d.code+'">'+d.name+'</option>').join('')+""")
rep("""          UNITS.map(u=>'<option value="'+u.code+'">'+u.name+'</option>').join('')+""",
    """          activeOnly(UNITS).map(u=>'<option value="'+u.code+'">'+u.name+'</option>').join('')+""")
rep("""          SHIFT_MASTER.map(sm=>'<option value="'+sm.code+'">'+sm.name+'</option>').join('')+""",
    """          activeOnly(SHIFT_MASTER).filter(sm=>!sm.allowedDesignations || !sm.allowedDesignations.length).map(sm=>'<option value="'+sm.code+'">'+sm.name+'</option>').join('')+""")
rep("""        TASK_TEMPLATES.map(tt=>'<option value="'+tt.id+'">'+tt.title+'</option>').join('')+""",
    """        TASK_TEMPLATES.filter(tt=>!tt.suspended).map(tt=>'<option value="'+tt.id+'">'+tt.title+'</option>').join('')+""")

# Department / Designation masters
rep("""  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Code</th><th>'+opts.itemLabel+'</th><th>Staff using it</th><th></th></tr></thead><tbody>'+""",
    """  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Code</th><th>'+opts.itemLabel+'</th><th>Staff using it</th><th>Status</th><th></th></tr></thead><tbody>'+""")
rep("""      '<td class="mono">'+count+'</td>'+
      '<td><button class="iconbtn danger" data-del-idx="'+i+'" '+(count>0?'title="In use — reassign staff first"':'')+'>Remove</button></td>'+""",
    """      '<td class="mono">'+count+'</td>'+
      '<td>'+(v.suspended?'<span class="badge slate">Suspended</span>':'<span class="badge teal">Active</span>')+'</td>'+
      '<td>'+suspendBtn('data-susp-idx', i, v.suspended)+'</td>'+""")
rep_re(r"in use by staff can\\'t be removed — reassign those staff first\.</div>';",
       "can\\\\'t be deleted — <b>Suspend</b> it instead: it stays on staff who already have it but is no longer offered for new staff. Reactivate any time.</div>';")
rep("""  body.querySelectorAll('[data-del-idx]').forEach(btn=>{
    btn.onclick = ()=>{
      const i = parseInt(btn.dataset.delIdx);
      if(opts.usedCountFn(opts.list[i])>0){ alert('This '+opts.itemLabel.toLowerCase()+' is still assigned to staff — reassign them first.'); return; }
      opts.onRemove(i);
    };
  });""", """  body.querySelectorAll('[data-susp-idx]').forEach(btn=>{
    btn.onclick = ()=>{
      const item = opts.list[parseInt(btn.dataset.suspIdx)];
      const n = opts.usedCountFn(item);
      if(!item.suspended && n>0 && !confirm('Suspend "'+item.name+'"? '+n+' staff still have it — they keep it, but it will not be offered for new staff.')) return;
      item.suspended = !item.suspended;
      renderAdminMasters();
    };
  });""")

# Unit master
rep("""  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Code</th><th>Unit / Branch name</th><th>Staff</th><th></th></tr></thead><tbody>'+""",
    """  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Code</th><th>Unit / Branch name</th><th>Staff</th><th>Status</th><th></th></tr></thead><tbody>'+""")
rep("""      '<td class="mono">'+count+'</td>'+
      '<td><button class="iconbtn danger" data-del-idx="'+i+'">Remove</button></td>'+""",
    """      '<td class="mono">'+count+'</td>'+
      '<td>'+(u.suspended?'<span class="badge slate">Suspended</span>':'<span class="badge teal">Active</span>')+'</td>'+
      '<td>'+suspendBtn('data-susp-unit', i, u.suspended)+'</td>'+""")
rep(""" A unit with staff still assigned can\\'t be removed.</div>';""",
    """ Units can\\'t be deleted — <b>Suspend</b> one to stop offering it for new staff (staff already there keep it until transferred).</div>';""")
rep("""  body.querySelectorAll('[data-del-idx]').forEach(btn=>{
    btn.onclick = ()=>{
      const i = parseInt(btn.dataset.delIdx);
      if(STAFF.some(s=>s.unitCode===UNITS[i].code)){ alert('This unit still has staff assigned — reassign them first.'); return; }
      if(UNITS.length<=1){ alert('Keep at least one unit.'); return; }
      UNITS.splice(i,1);
      renderAdminMasters();
    };
  });""", """  body.querySelectorAll('[data-susp-unit]').forEach(btn=>{
    btn.onclick = ()=>{
      const u = UNITS[parseInt(btn.dataset.suspUnit)];
      if(!u.suspended && activeOnly(UNITS).length<=1){ alert('Keep at least one active unit.'); return; }
      const n = STAFF.filter(s=>s.unitCode===u.code).length;
      if(!u.suspended && n>0 && !confirm('Suspend "'+u.name+'"? '+n+' staff are still in this unit — they stay until transferred.')) return;
      u.suspended = !u.suspended;
      renderAdminMasters();
    };
  });""")

# Shift master
rep("""      '<td><button class="iconbtn danger" data-del-shift="'+s.code+'">Remove</button></td>'+""",
    """      '<td>'+suspendBtn('data-susp-shift', s.code, s.suspended)+suspendedTag(s)+'</td>'+""")
rep("""  body.querySelectorAll('[data-del-shift]').forEach(btn=>{
    btn.onclick = ()=>{
      const idx = SHIFT_MASTER.findIndex(s=>s.code===btn.dataset.delShift);
      if(idx>-1 && SHIFT_MASTER.length>1) SHIFT_MASTER.splice(idx,1);
      else alert('Keep at least one shift type.');
      renderShiftMaster();
    };
  });""", """  body.querySelectorAll('[data-susp-shift]').forEach(btn=>{
    btn.onclick = ()=>{
      const s = shiftByCode(btn.dataset.suspShift);
      if(!s) return;
      if(!s.suspended && activeOnly(SHIFT_MASTER).length<=1){ alert('Keep at least one active shift type.'); return; }
      s.suspended = !s.suspended;
      renderShiftMaster();
    };
  });""")

# Holiday calendar
rep("""  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Date</th><th>Name</th><th></th></tr></thead><tbody>'+
  (HOLIDAYS.map((h,i)=>(""", """  '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Date</th><th>Name</th><th>Status</th><th></th></tr></thead><tbody>'+
  (HOLIDAYS.map((h,i)=>(""")
rep("""      '<td><button class="iconbtn danger" data-del-hol="'+i+'">Remove</button></td>'+""",
    """      '<td>'+(h.suspended?'<span class="badge slate">Suspended</span>':'<span class="badge teal">Active</span>')+'</td>'+
      '<td>'+suspendBtn('data-susp-hol', i, h.suspended)+'</td>'+""")
rep("""  body.querySelectorAll('[data-del-hol]').forEach(btn=>{
    btn.onclick = ()=>{ HOLIDAYS.splice(parseInt(btn.dataset.delHol),1); renderAdminMasters(); };
  });""", """  body.querySelectorAll('[data-susp-hol]').forEach(btn=>{
    btn.onclick = ()=>{ const h = HOLIDAYS[parseInt(btn.dataset.suspHol)]; h.suspended = !h.suspended; renderAdminMasters(); };
  });""")
rep("""      HOLIDAYS.push({date:v.date, name:v.name});""",
    """      const ex = HOLIDAYS.find(h=>h.date===v.date);
      if(ex){ ex.name = v.name; ex.suspended = false; } else HOLIDAYS.push({date:v.date, name:v.name});""")

# Task templates
rep("""            '<td><button class="iconbtn danger" data-del-tt="'+i+'">Remove</button></td>'+""",
    """            '<td>'+suspendBtn('data-susp-tt', i, tt.suspended)+suspendedTag(tt)+'</td>'+""")
rep("""    modalRoot.querySelectorAll('[data-del-tt]').forEach(btn=>{
      btn.onclick = ()=>{ TASK_TEMPLATES.splice(parseInt(btn.dataset.delTt),1); render(); };
    });""", """    modalRoot.querySelectorAll('[data-susp-tt]').forEach(btn=>{
      btn.onclick = ()=>{ const t = TASK_TEMPLATES[parseInt(btn.dataset.suspTt)]; t.suspended = !t.suspended; render(); };
    });""")

# Staff Master: name read-only, Suspend instead of Remove, suspended staff listed with Reactivate
rep("""      '<td><input class="editable" data-field="name" value="'+escapeAttr(e.name)+'"></td>'+""",
    """      '<td style="white-space:nowrap;">'+e.name+'</td>'+""")
rep("""<button class="iconbtn danger" data-del="'+e.empNo+'">Remove</button>""",
    """<button class="iconbtn danger" data-del="'+e.empNo+'">Make inactive</button>""")
rep("""  body.querySelectorAll('[data-del]').forEach(btn=>{
    btn.onclick = ()=>{
      const id = btn.dataset.del;
      const idx = STAFF.findIndex(x=>x.empNo===id);
      if(idx>-1) STAFF.splice(idx,1);
      renderAdminStaff();
    };
  });""", """  body.querySelectorAll('[data-del]').forEach(btn=>{
    btn.onclick = ()=>{
      const id = btn.dataset.del;
      const idx = STAFF.findIndex(x=>x.empNo===id);
      if(idx<0) return;
      if(!confirm('Make '+STAFF[idx].name+' ('+id+') inactive (left the organisation)? They drop out of attendance, payroll and sign-in until reactivated. Their records are kept.')) return;
      const s = STAFF.splice(idx,1)[0];
      (env.data.SUSPENDED_STAFF = env.data.SUSPENDED_STAFF || []).push(s);
      renderAdminStaff();
    };
  });
  renderSuspendedStaff(body);""")
rep("""function openStaffDetailsModal(empNo){""", """let staffStatusView = 'active';
function renderSuspendedStaff(body){
  const sel = document.getElementById('staffStatusSel');
  if(sel){ sel.value = staffStatusView; sel.onchange = ()=>{ staffStatusView = sel.value; renderAdminStaff(); }; }
  if(staffStatusView !== 'inactive') return;
  [...body.children].forEach(c=>{ if(!c.classList.contains('emp-toolbar')) c.style.display='none'; });
  const q = (typeof staffQuery==='string' ? staffQuery : '').toLowerCase();
  const list = env.data.SUSPENDED_STAFF || [];
  const shown = list.filter(s=>(s.name+s.empNo+(s.dbRef||'')).toLowerCase().includes(q));
  if(!shown.length){ body.insertAdjacentHTML('beforeend','<div class="footnote" style="margin-top:18px;">No inactive staff'+(q?' match the search':'')+'.</div>'); return; }
  body.insertAdjacentHTML('beforeend', ''+
    '<div class="section-title" style="margin-top:18px;">Inactive staff — left the organisation ('+shown.length+')</div>'+
    '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Staff Ref</th><th>Code</th><th>Name</th><th>Unit</th><th></th></tr></thead><tbody>'+
    shown.map(s=>'<tr class="row-wo"><td class="mono hint">'+(s.dbRef||'')+'</td><td class="mono">'+s.empNo+'</td><td>'+s.name+'</td><td>'+unitName(s.unitCode)+'</td>'+
      '<td><button class="iconbtn" data-react="'+s.empNo+'">Make active</button></td></tr>').join('')+
    '</tbody></table></div>');
  body.querySelectorAll('[data-react]').forEach(btn=> btn.onclick = ()=>{
    const i = list.findIndex(s=>s.empNo===btn.dataset.react);
    if(i<0) return;
    const s = list.splice(i,1)[0];
    STAFF.push(s);
    if(!ATTENDANCE[s.empNo]) ATTENDANCE[s.empNo] = {primaryShift: s.shiftCode || null, records: []};
    renderAdminStaff();
  });
}

function openStaffDetailsModal(empNo){""")

# ── 24. modern sign-in screen in the Selvantra Technologies theme (sign-in only) ──
rep_re(r"function renderStaffLogin\(errorMsg\)\{\n  staffView\.innerHTML = ''\+\n.*?  '</div></div>';\n",
       """function renderStaffLogin(errorMsg){
  root.classList.add('hr-auth');
  staffView.innerHTML = authShell('staff', errorMsg);
  wireAuthShell();
""")
rep_re(r"function renderAdminLogin\(errorMsg\)\{\n  adminView\.innerHTML = ''\+\n.*?  '</div></div>';\n",
       """function renderAdminLogin(errorMsg){
  root.classList.add('hr-auth');
  adminView.innerHTML = authShell('admin', errorMsg);
  wireAuthShell();
""")
rep("""function renderStaffDashboard(){
""", """function renderStaffDashboard(){
  root.classList.remove('hr-auth');
""")
rep("""  if(!adminLoggedIn || !currentAdminAccount){ renderAdminLogin(); return; }
""", """  if(!adminLoggedIn || !currentAdminAccount){ renderAdminLogin(); return; }
  root.classList.remove('hr-auth');
""")
rep("""async function tryStaffLogin(id, pw){""", """function authShell(kind, errorMsg){
  const staff = kind==='staff';
  const field = (id, label, type, attrs)=> '<div class="auth-field">'+
    '<input id="'+id+'" type="'+type+'" placeholder=" " '+(attrs||'')+'>'+
    '<label for="'+id+'">'+label+'</label>'+
    (type==='password' ? '<button type="button" class="auth-eye" data-eye="'+id+'" aria-label="Show password" title="Show password">'+
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>'+
    '</button>' : '')+
  '</div>';
  return ''+
  '<div class="auth">'+
    '<aside class="auth-brand">'+
      '<div class="auth-brand-top">'+
        '<div class="auth-logo">WM</div>'+
        '<div><div class="auth-app">WestMed Payroll System</div><div class="auth-app-sub">Attendance &middot; Leave &middot; Tasks &middot; Payroll</div></div>'+
      '</div>'+
      '<div class="auth-hero">'+
        '<div class="auth-kicker">Workforce &amp; payroll platform</div>'+
        '<h1>Systems That Work.<br><span>Businesses That Scale.</span></h1>'+
        '<p>Shift attendance, leave and permission, tasks and payroll &mdash; in one secure place for every WestMed unit.</p>'+
        '<ul class="auth-points">'+
          '<li>Biometric attendance import</li>'+
          '<li>Shift-aware lateness &amp; payroll</li>'+
          '<li>Payslips on any device</li>'+
        '</ul>'+
      '</div>'+
      '<div class="auth-brand-foot">Powered by <a href="https://selvantra.com" target="_blank" rel="noopener">Selvantra Technologies</a></div>'+
    '</aside>'+
    '<main class="auth-main">'+
      '<div class="auth-card">'+
        '<div class="auth-seg" role="tablist" aria-label="Sign in as">'+
          '<button type="button" role="tab" data-go="staff" aria-selected="'+staff+'" class="'+(staff?'on':'')+'">Staff</button>'+
          '<button type="button" role="tab" data-go="admin" aria-selected="'+(!staff)+'" class="'+(!staff?'on':'')+'">Admin / Manager</button>'+
        '</div>'+
        '<h2>'+(staff?'Welcome back':'Admin console')+'</h2>'+
        '<p class="auth-sub">'+(staff?'Sign in with your Staff Code and password.':'Administrators use their username or email; managers use their Staff Code.')+'</p>'+
        (staff ? field('staffIdInput','Staff Code','text','inputmode="numeric" autocomplete="username" autocapitalize="off"')
               : field('adminUserInput','Username, email or Staff Code','text','autocomplete="username" autocapitalize="off"'))+
        field(staff?'staffPwInput':'adminPwInput','Password','password','autocomplete="current-password"')+
        '<div class="auth-caps" id="authCaps" hidden>Caps Lock is on</div>'+
        '<div class="error-text auth-err" role="alert">'+(errorMsg||'')+'</div>'+
        '<button class="auth-btn" id="'+(staff?'staffLoginBtn':'adminLoginBtn')+'">Sign in'+
          '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'+
        '</button>'+
        '<ul class="auth-notes">'+
          (staff ? '<li>First sign-in: your password is your Staff Code until you change it.</li>'
                 : '<li>Managers: Role must be Manager in Staff Master.</li>')+
          '<li>Signing in here signs this account out of any other device.</li>'+
        '</ul>'+
      '</div>'+
      '<footer class="auth-foot">&copy; 2026&ndash;2030 Selvantra Technologies &middot; <a href="https://selvantra.com" target="_blank" rel="noopener">selvantra.com</a></footer>'+
    '</main>'+
  '</div>';
}
function wireAuthShell(){
  document.querySelectorAll('.auth-seg [data-go]').forEach(b=> b.onclick = ()=>{
    const target = document.querySelector('#roleSwitch button[data-role="'+b.dataset.go+'"]');
    if(target) target.click();
  });
  document.querySelectorAll('.auth-eye').forEach(b=> b.onclick = ()=>{
    const inp = document.getElementById(b.dataset.eye);
    const show = inp.type==='password';
    inp.type = show ? 'text' : 'password';
    b.classList.toggle('on', show);
    b.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    inp.focus();
  });
  const caps = document.getElementById('authCaps');
  document.querySelectorAll('.auth-field input[type="password"]').forEach(inp=>{
    const check = (e)=>{ if(caps && e.getModifierState) caps.hidden = !e.getModifierState('CapsLock'); };
    inp.addEventListener('keydown', check); inp.addEventListener('keyup', check);
  });
  const first = document.querySelector('.auth-field input');
  if(first && !('ontouchstart' in window)) setTimeout(()=> first.focus(), 0);
}

async function tryStaffLogin(id, pw){""")

# ── 25. staff login: attendance only — salary/deduction/net figures hidden unless the admin
#        turns on Payroll settings → "Show salary details to staff" (PAYROLL_SETTINGS.staffSalaryVisible) ──
rep("""function profileAndStats(result){
  const {emp, summary} = result;""", """function staffSalaryHidden(){ return !PAYROLL_SETTINGS.staffSalaryVisible; }
function profileAndStats(result, hideSal){
  const {emp, summary} = result;""")
rep("""    '<div style="display:flex;gap:8px;flex-wrap:wrap;">'+
      '<span class="badge teal">Gross Salary '+fmtMoney(emp.netSalary)+'</span>'+
      ((summary.totalDeduction+summary.statutoryDeduction)>0.5 ? '<span class="badge rose">Net Payable '+fmtMoney(summary.finalNet)+'</span>' : '<span class="badge teal">No deductions this cycle</span>')+
    '</div>'+""", """    (hideSal ? '' : '<div style="display:flex;gap:8px;flex-wrap:wrap;">'+
      '<span class="badge teal">Gross Salary '+fmtMoney(emp.netSalary)+'</span>'+
      ((summary.totalDeduction+summary.statutoryDeduction)>0.5 ? '<span class="badge rose">Net Payable '+fmtMoney(summary.finalNet)+'</span>' : '<span class="badge teal">No deductions this cycle</span>')+
    '</div>')+""")
rep("""    stat('Lateness / LOP deduction', fmtMoney(summary.totalDeduction), summary.totalDeduction>0.5?'rose':'')+
    stat('PF + ESI + PT + other', fmtMoney(summary.statutoryDeduction), summary.statutoryDeduction>0.5?'rose':'')+
    stat('Overtime pay', fmtMoney(summary.otPay), summary.otPay>0.5?'teal':'')+
    stat('Net payable', fmtMoney(summary.finalNet), 'teal')+""", """    (hideSal ? '' :
    stat('Lateness / LOP deduction', fmtMoney(summary.totalDeduction), summary.totalDeduction>0.5?'rose':'')+
    stat('PF + ESI + PT + other', fmtMoney(summary.statutoryDeduction), summary.statutoryDeduction>0.5?'rose':'')+
    stat('Overtime pay', fmtMoney(summary.otPay), summary.otPay>0.5?'teal':'')+
    stat('Net payable', fmtMoney(summary.finalNet), 'teal'))+""")
rep("""function attendanceTable(result){""", """function attendanceTable(result, hideSal){""")
rep("""      '<td class="mono">'+ded+'</td>'+
      '<td class="mono">'+fmtMoney(r.runningNet)+'</td>'+""", """      (hideSal ? '' : '<td class="mono">'+ded+'</td>'+
      '<td class="mono">'+fmtMoney(r.runningNet)+'</td>')+""")
rep("""    '<th>Date</th><th>Day</th><th>Status</th><th>Shift</th><th>In</th><th>Out</th><th>Late</th><th>Permission</th><th>OT</th><th>Deduction</th><th>Net to date</th><th>Note</th>'+""",
    """    '<th>Date</th><th>Day</th><th>Status</th><th>Shift</th><th>In</th><th>Out</th><th>Late</th><th>Permission</th><th>OT</th>'+(hideSal ? '' : '<th>Deduction</th><th>Net to date</th>')+'<th>Note</th>'+""")
rep("""      ['overview','ledger','tasks','leave','payslip'].map(t=>'<button data-tab="'+t+'" class="'+(staffTab===t?'active':'')+'">'+
        ({overview:'Overview', ledger:'My Shift & Salary', tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t]+'</button>').join('')+""",
    """      ['overview','ledger','tasks','leave'].concat(staffSalaryHidden() ? [] : ['payslip']).map(t=>'<button data-tab="'+t+'" class="'+(staffTab===t?'active':'')+'">'+
        ({overview:'Overview', ledger:(staffSalaryHidden() ? 'My Attendance' : 'My Shift & Salary'), tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t]+'</button>').join('')+""")
rep("""  staffView.innerHTML = ''+
  '<div class="card pad">'+
    '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;" class="no-print">'+
      '<div class="section-title" style="margin:0;">My Workspace</div>'+""", """  if(staffTab==='payslip' && staffSalaryHidden()) staffTab = 'overview';
  staffView.innerHTML = ''+
  '<div class="card pad">'+
    '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;" class="no-print">'+
      '<div class="section-title" style="margin:0;">My Workspace</div>'+""")
rep("""  if(staffTab==='overview'){
    const coveringFor""", """  const hideSal = staffSalaryHidden();
  if(staffTab==='overview'){
    const coveringFor""")
rep("""      profileAndStats(result)+
      (coveringFor.length""", """      profileAndStats(result, hideSal)+
      (coveringFor.length""")
rep("""    body.innerHTML = profileAndStats(result) + attendanceTable(result) +
      '<div class="footnote">Shift is auto-suggested""", """    body.innerHTML = profileAndStats(result, hideSal) + attendanceTable(result, hideSal) +
      '<div class="footnote">Shift is auto-suggested""")
rep("""  '<div class="section-title" style="margin-top:0;">Pay cycle</div>'+""",
    """  '<div class="section-title" style="margin-top:0;">Staff login</div>'+
  '<div class="form-row"><label><input type="checkbox" id="psStaffSal" '+(p.staffSalaryVisible?'checked':'')+'> Show salary details to staff (gross, LOP deduction, PF/ESI/PT, overtime pay, net payable, payslip)</label></div>'+
  '<div class="hint">When off, staff see only their attendance, tasks and leave.</div>'+
  '<div class="section-title">Pay cycle</div>'+""")
rep("""    p.ot.graceMin = parseFloat(document.getElementById('psOtGrace').value) || 0;""",
    """    p.ot.graceMin = parseFloat(document.getElementById('psOtGrace').value) || 0;
    p.staffSalaryVisible = document.getElementById('psStaffSal').checked;""")

# ── 26. lateness is measured against the shift nearest the IN punch — except staff on the
#        General Shift, who stay on it. Shift Planner overrides still win. ──
rep("""/* Resolution order for a given staff+date: (1) Shift Planner override, (2) the staff's
   Shift Master mapping from Staff Master, (3) auto-detect nearest shift from IN time. */
function effectiveShift(empNo, date, inMin){
  const override = ROSTER[rosterKey(empNo, date)];
  if(override) return shiftByCode(override);
  const emp = findStaff(empNo);
  if(emp && emp.shiftCode && shiftByCode(emp.shiftCode)) return shiftByCode(emp.shiftCode);
  return nearestShift(inMin);
}""", """/* Resolution order for a given staff+date: (1) Shift Planner override, (2) staff whose
   Staff Master shift is the General Shift stay on it, (3) everyone else: the active shift
   (other than General) they're eligible for whose start is nearest the IN punch. With no
   IN punch, their Staff Master shift applies. */
function isGeneralShift(s){ return !!s && /general/i.test(s.name || ''); }
function effectiveShift(empNo, date, inMin){
  const override = ROSTER[rosterKey(empNo, date)];
  if(override && shiftByCode(override)) return shiftByCode(override);
  const emp = findStaff(empNo);
  const own = emp && emp.shiftCode ? shiftByCode(emp.shiftCode) : null;
  if(isGeneralShift(own)) return own;
  if(!(inMin > 0) && own) return own;
  const pool = activeOnly(SHIFT_MASTER).filter(s=>!isGeneralShift(s) && shiftAllowedFor(s, emp));
  if(!pool.length) return own || nearestShift(inMin);
  let best=pool[0], bd=Infinity;
  for(const s of pool){ const d=Math.abs(inMin-shiftStartMin(s)); if(d<bd){ bd=d; best=s; } }
  return best;
}""")
rep("""A gold ring marks a manual override; a red dot""",
    """Without an override, General Shift staff are checked against the General Shift and everyone else against the shift nearest their IN punch. A gold ring marks a manual override; a red dot""")
rep("""Shift is auto-suggested from IN time (9-10 AM &middot; 2-3 PM &middot; 8-9 PM), or set by your admin""",
    """Shift is the General Shift if that is your assigned shift; otherwise the shift whose start is nearest your IN time. It can also be set by your admin""")

# ── 27. PF and ESI are off unless an administrator ticks them on the staff record ──
rep("const pfDeduction = (PAYROLL_SETTINGS.pf.enabled && (emp.pfApplicable??true))",
    "const pfDeduction = (PAYROLL_SETTINGS.pf.enabled && (emp.pfApplicable??false))")
rep("const esiEligible = emp.esiApplicable ?? (grossPay<=PAYROLL_SETTINGS.esi.ceiling);",
    "const esiEligible = emp.esiApplicable ?? false;")
rep("""id="sdPf" '+((e.pfApplicable??true)?'checked':'')""", """id="sdPf" '+((e.pfApplicable??false)?'checked':'')""")
rep("""id="sdEsi" '+((e.esiApplicable ?? (e.netSalary<=21000))?'checked':'')""", """id="sdEsi" '+((e.esiApplicable??false)?'checked':'')""")
rep("pfApplicable: true, esiApplicable: netSalary<=21000,", "pfApplicable: false, esiApplicable: false,")

# ── 28. Overview explorer: every card, chart bar, bar-list row and table row on the Overview opens a
#        drill-down window. Each level links deeper (unit → department → staff → day-by-day sheet;
#        staff → manager / reports / tasks / leave), with a breadcrumb to step back. Managers explore
#        only their own reports, with salary figures hidden. ──
rep("""function stat(k,v,cls){
  return '<div class="stat"><div class="k">'+k+'</div><div class="v'+(cls?' '+cls:'')+'">'+v+'</div></div>';
}""", """function stat(k,v,cls,link){
  return '<div class="stat'+(link?' stat-link':'')+'"'+(link?link+' role="button" tabindex="0"':'')+'><div class="k">'+k+'</div><div class="v'+(cls?' '+cls:'')+'">'+v+'</div></div>';
}""")
rep("""    series.map(s=>{
      const h = s.value==null ? 3 : Math.max(4, Math.round((s.value/max)*76));
      return '<div title="'+escapeAttr(s.label+': '+(s.value==null?'no data':s.value+(opts.suffix||'')))+'" style="flex:0 0 auto;""",
    """    series.map((s,ix)=>{
      const h = s.value==null ? 3 : Math.max(4, Math.round((s.value/max)*76));
      return '<div'+(opts.links?' class="x-bar"'+opts.links[ix]:'')+' title="'+escapeAttr(s.label+': '+(s.value==null?'no data':s.value+(opts.suffix||'')))+'" style="flex:0 0 auto;""")
rep("""    items.map(i=>'<div style="display:flex;align-items:center;gap:8px;">'+""",
    """    items.map((i,ix)=>'<div'+(opts.links?' class="x-hover"'+opts.links[ix]:'')+' style="display:flex;align-items:center;gap:8px;">'+""")
rep("""    segments.map(s=> s.value>0 ? '<div title="'+escapeAttr(s.label+': '+fmtMoney(s.value))+'" style="width:""",
    """    segments.map(s=> s.value>0 ? '<div'+(s.link?' class="x-bar"'+s.link:'')+' title="'+escapeAttr(s.label+': '+fmtMoney(s.value))+'" style="width:""")
rep("""    segments.map(s=>'<span style="font-size:11.5px;color:var(--slate);display:flex;align-items:center;gap:5px;">""",
    """    segments.map(s=>'<span'+(s.link?' class="x-hover"'+s.link:'')+' style="font-size:11.5px;color:var(--slate);display:flex;align-items:center;gap:5px;">""")

# explorer core + nodes
rep("function renderManagerOverview(){", r"""/* ---- Overview explorer ---- */
let explorerStack = [];
let explorerLinks = [];
/* registers a drill-down target for the HTML being built; returns the attribute to put on the clickable element */
function xl(make){ explorerLinks.push(make); return ' data-xl="'+(explorerLinks.length-1)+'"'; }
function xIsManager(){ return !!(currentAdminAccount && currentAdminAccount.role==='manager'); }
function xCanSee(empNo){
  if(!xIsManager()) return true;
  const me = currentAdminAccount.username;
  const s = findStaff(empNo);
  return empNo===me || !!(s && s.reportingManager===me);
}
function xStaffLink(empNo, fallback){
  const s = findStaff(empNo);
  if(!s) return escapeHTML(fallback || empNo || '—');
  return xCanSee(empNo) ? '<button class="x-link"'+xl(()=>xStaff(empNo))+'>'+escapeHTML(s.name)+'</button>' : escapeHTML(s.name);
}
function wireExplore(container, links){
  container.querySelectorAll('[data-xl]').forEach(el=>{
    const go = e=>{
      e.preventDefault(); e.stopPropagation();
      const node = links[+el.dataset.xl]();
      if(!node) return;
      if(container.id==='modalRoot') explorerStack.push(node); else explorerStack = [node];
      renderExplorer();
    };
    el.onclick = go;
    if(el.getAttribute('tabindex')!==null) el.onkeydown = e=>{ if(e.key==='Enter' || e.key===' ') go(e); };
  });
}
function renderExplorer(){
  const modalRoot = document.getElementById('modalRoot');
  if(!explorerStack.length){ modalRoot.innerHTML = ''; return; }
  explorerLinks = [];
  const node = explorerStack[explorerStack.length-1];
  const content = node.build();
  const last = explorerStack.length-1;
  const crumbs = explorerStack.map((n,i)=> i===last
    ? '<span class="x-crumb current">'+escapeHTML(n.title)+'</span>'
    : '<button class="x-crumb" data-crumb="'+i+'">'+escapeHTML(n.title)+'</button>').join('<span class="x-sep">›</span>');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal">'+
    '<div class="modal-head"><div class="x-crumbs">'+(last>0?'<button class="iconbtn" id="xBack">← Back</button>':'')+crumbs+'</div><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+content+'</div>'+
  '</div></div>';
  const close = ()=>{ explorerStack = []; modalRoot.innerHTML = ''; };
  document.getElementById('modalClose').onclick = close;
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
  const back = document.getElementById('xBack');
  if(back) back.onclick = ()=>{ explorerStack.pop(); renderExplorer(); };
  modalRoot.querySelectorAll('[data-crumb]').forEach(b=> b.onclick = ()=>{ explorerStack.length = +b.dataset.crumb+1; renderExplorer(); });
  wireExplore(modalRoot, explorerLinks);
  document.getElementById('modalBack').scrollTop = 0;
}
function xHint(t){ return '<div class="hint" style="margin-bottom:10px;">'+t+'</div>'; }
function xTable(head, rows, empty){
  return '<div class="tbl-scroll"><table class="narrow"><thead><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
    (rows.join('') || '<tr><td colspan="'+head.length+'" class="note">'+(empty||'Nothing here.')+'</td></tr>')+'</tbody></table></div>';
}
function xRow(link, cells){ return '<tr'+(link?' class="clickable-row"'+link:'')+'>'+cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>'; }
const xMono = v=> '<span class="mono">'+v+'</span>';
function xGroup(list, keyFn){
  const out = {};
  list.forEach(s=>{ const k = keyFn(s) || ''; (out[k] = out[k] || []).push(s); });
  return Object.entries(out).sort((a,b)=>b[1].length-a[1].length);
}
function xSum(list, fn){ return list.reduce((t,s)=>{ const c = computeCycle(s.empNo); return t + (c ? fn(c) : 0); }, 0); }

/* staff grouped Unit → Department → staff */
function xStaffTree(title, list, hint){
  return {title, build: ()=>{
    const hideSal = xIsManager();
    const rows = xGroup(list, s=>s.unitCode).map(([code, members])=> xRow(xl(()=>xDeptTree(unitName(code)||'No unit', members)), [
      escapeHTML(unitName(code)||'No unit'), xMono(members.length), xMono(xSum(members, c=>c.summary.presentDays)),
      xMono(xSum(members, c=>c.summary.lateDays))].concat(hideSal ? [] : [xMono(fmtMoney(xSum(members, c=>c.emp.netSalary)))])));
    return (hint ? xHint(hint) : '')+
      xTable(['Unit','Staff','Present days','Late instances'].concat(hideSal ? [] : ['Payroll cost']), rows, 'No staff.')+
      '<div style="margin-top:10px;"><button class="iconbtn"'+xl(()=>xStaffList('All '+list.length+' staff', list))+'>Show all '+list.length+' as one list ›</button></div>';
  }};
}
function xDeptTree(title, list){
  return {title, build: ()=>{
    const hideSal = xIsManager();
    const rows = xGroup(list, s=>s.department).map(([code, members])=> xRow(xl(()=>xStaffList(deptName(code)||'No department', members)), [
      escapeHTML(deptName(code)||'No department'), xMono(members.length), xMono(xSum(members, c=>c.summary.presentDays)),
      xMono(xSum(members, c=>c.summary.lateDays))].concat(hideSal ? [] : [xMono(fmtMoney(xSum(members, c=>c.emp.netSalary)))])));
    return xTable(['Department','Staff','Present days','Late instances'].concat(hideSal ? [] : ['Payroll cost']), rows, 'No staff.')+
      '<div style="margin-top:10px;"><button class="iconbtn"'+xl(()=>xStaffList(title+' · all staff', list))+'>Show all '+list.length+' as one list ›</button></div>';
  }};
}
function xStaffList(title, list, hint){
  return {title, build: ()=>{
    const hideSal = xIsManager();
    const rows = list.slice().sort((a,b)=>a.name.localeCompare(b.name)).map(s=>{
      const c = computeCycle(s.empNo); const sm = c ? c.summary : {};
      return xRow(xCanSee(s.empNo) ? xl(()=>xStaff(s.empNo)) : '', [xMono(s.empNo), escapeHTML(s.name), escapeHTML(deptName(s.department)||'—'),
        escapeHTML(desgName(s.designation)||'—'), escapeHTML(unitName(s.unitCode)||'—'), xMono(sm.presentDays||0), xMono(sm.absentDays||0), xMono(sm.lateDays||0)]
        .concat(hideSal ? [] : [xMono(fmtMoney((sm.totalDeduction||0)+(sm.statutoryDeduction||0)))]));
    });
    return (hint ? xHint(hint) : '')+
      xTable(['Code','Name','Department','Designation','Unit','Present','Absent','Late'].concat(hideSal ? [] : ['Deduction']), rows, 'No staff.');
  }};
}
/* staff ranked by one figure (late days, LOP, PF …) — zero rows left out */
function xRanked(title, list, valueFn, label, money, hint){
  return {title, build: ()=>{
    const ranked = list.map(s=>{ const c = computeCycle(s.empNo); return {s, v: c ? valueFn(c) : 0}; }).filter(x=>x.v>0.004).sort((a,b)=>b.v-a.v);
    const total = ranked.reduce((t,x)=>t+x.v,0);
    const rows = ranked.map(x=> xRow(xCanSee(x.s.empNo) ? xl(()=>xStaff(x.s.empNo)) : '', [xMono(x.s.empNo), escapeHTML(x.s.name),
      escapeHTML(deptName(x.s.department)||'—'), escapeHTML(unitName(x.s.unitCode)||'—'), xMono(money ? fmtMoney(x.v) : x.v)]));
    return xHint((hint ? hint+' ' : '')+ranked.length+' staff &middot; total '+(money ? fmtMoney(total) : total)+'.')+
      xTable(['Code','Name','Department','Unit',label], rows, 'Nobody has any for this cycle.');
  }};
}
function xStaff(empNo){
  const s = findStaff(empNo);
  if(!s || !xCanSee(empNo)) return null;
  return {title: s.name, build: ()=>{
    const hideSal = xIsManager();
    const r = computeCycle(empNo);
    const mgr = findStaff(s.reportingManager);
    const reports = STAFF.filter(x=>x.reportingManager===empNo);
    const tasks = TASKS.filter(t=>t.assignedTo===empNo);
    const leaves = LEAVES.filter(l=>l.empNo===empNo);
    const sh = shiftByCode(s.shiftCode);
    const btn = (label, link)=> link ? '<button class="iconbtn"'+link+'>'+label+' ›</button>' : '';
    return ''+
      '<div class="x-links">'+
        '<span class="badge slate">'+escapeHTML(unitName(s.unitCode)||'No unit')+'</span>'+
        '<span class="badge slate">'+escapeHTML(deptName(s.department)||'No department')+'</span>'+
        '<span class="badge slate">'+escapeHTML(desgName(s.designation)||'No designation')+'</span>'+
        '<span class="badge slate">'+escapeHTML(sh ? sh.name : 'No shift')+'</span>'+
        (mgr ? btn('Reporting manager: '+escapeHTML(mgr.name), xCanSee(mgr.empNo) ? xl(()=>xStaff(mgr.empNo)) : '') || '<span class="badge slate">Manager: '+escapeHTML(mgr.name)+'</span>' : '<span class="badge rose">No reporting manager</span>')+
        (reports.length ? btn(reports.length+' report'+(reports.length>1?'s':''), xl(()=>xStaffList('Reports of '+s.name, reports))) : '')+
        btn(tasks.length+' task'+(tasks.length===1?'':'s'), xl(()=>xTaskList('Tasks · '+s.name, tasks)))+
        btn(leaves.length+' leave / permission request'+(leaves.length===1?'':'s'), xl(()=>xLeaveList('Leave · '+s.name, leaves)))+
      '</div>'+
      (r ? profileAndStats(r, hideSal) + attendanceTable(r, hideSal) : '<div class="note">No attendance in this pay cycle.</div>');
  }};
}
function xTaskList(title, tasks, hint){
  return {title, build: ()=> (hint ? xHint(hint) : '')+
    xTable(['Task','Assigned to','Assigned by','Due','Priority','Status'], tasks.map(t=>{
      const b = findStaff(t.assignedBy);
      return xRow(xl(()=>xTask(t.id)), [escapeHTML(t.title), escapeHTML((findStaff(t.assignedTo)||{}).name || t.assignedTo || '—'),
        escapeHTML(b ? b.name : (t.assignedBy || 'Admin')), xMono(t.dueDate ? fmtDate(t.dueDate) : '—'), escapeHTML(t.priority||'—'), statusPill(t.status)]);
    }), 'No tasks.')};
}
function xTaskGroups(title, tasks, hint){
  return {title, build: ()=>{
    const groups = xGroup(tasks, t=>t.status);
    return (hint ? xHint(hint) : '')+
      xTable(['Status','Tasks'], groups.map(([st, list])=> xRow(xl(()=>xTaskList(statusPill(st).replace(/<[^>]+>/g,''), list)), [statusPill(st), xMono(list.length)])), 'No tasks.')+
      '<div class="section-title" style="margin-top:16px;">All '+tasks.length+'</div>'+xTaskList(title, tasks).build();
  }};
}
function xTask(id){
  const t = TASKS.find(x=>x.id===id);
  if(!t) return null;
  return {title: t.title, build: ()=>{
    const kv = (k,v)=> '<tr><th style="width:190px;">'+k+'</th><td>'+v+'</td></tr>';
    const text = v=> v ? escapeHTML(v).replace(/\n/g,'<br>') : '—';
    return '<div class="tbl-scroll"><table class="narrow"><tbody>'+
      kv('Status', statusPill(t.status))+
      kv('Priority', escapeHTML(t.priority||'—'))+
      kv('Assigned to', xStaffLink(t.assignedTo))+
      kv('Assigned by', xStaffLink(t.assignedBy, t.assignedBy || 'Admin'))+
      kv('Created', xMono(t.createdDate ? fmtDate(t.createdDate) : '—'))+
      kv('Due', xMono(t.dueDate ? fmtDate(t.dueDate) : '—'))+
      kv('Description', text(t.description))+
      kv('Staff response', text(t.employeeResponseNote))+
      kv('Completion note', text(t.completionNote)+(t.completionDate ? ' <span class="hint">('+fmtDate(t.completionDate)+')</span>' : ''))+
      kv('Review note', text(t.reviewNote))+
    '</tbody></table></div>'+
    '<div class="footnote">Act on this task from the Tasks tab.</div>';
  }};
}
function xLeaveList(title, leaves, hint){
  return {title, build: ()=> (hint ? xHint(hint) : '')+
    xTable(['Staff','Type','Date','Reason','Covering','Status'], leaves.slice().sort((a,b)=>b.date.localeCompare(a.date)).map(l=>
      xRow('', [xStaffLink(l.empNo), escapeHTML(l.type)+(l.hours ? ' &middot; '+l.hours+'h' : ''), xMono(fmtDate(l.date)),
        '<span class="note">'+escapeHTML(l.reason||'—')+'</span>', l.altEmpNo ? xStaffLink(l.altEmpNo) : '—', statusPill(l.status)])), 'No requests.')+
    '<div class="footnote">Approve or reject from the Leave &amp; Permission tab.</div>'};
}
/* one day: every staff member's status, punch, shift and lateness (from the payroll engine) */
function xDay(date, list){
  return {title: fmtDate(date)+' ('+dayName(date)+')', build: ()=>{
    const order = {P:0, CL:1, A:2, WO:3, H:4};
    const items = list.map(s=>{ const c = computeCycle(s.empNo); return {s, r: c ? c.rows.find(x=>x.date===date) : null}; });
    const late = items.filter(x=>x.r && x.r.status==='P' && x.r.lateMin>(x.r.shift ? (x.r.shift.allowedLateMin??15) : 15));
    const count = st=> items.filter(x=>x.r && x.r.status===st).length;
    const rows = items.sort((a,b)=> (a.r ? order[a.r.status]??5 : 6)-(b.r ? order[b.r.status]??5 : 6) || ((b.r&&b.r.lateMin)||0)-((a.r&&a.r.lateMin)||0))
      .map(({s, r})=>{
        const g = r && r.shift ? (r.shift.allowedLateMin??15) : 15;
        return xRow(xCanSee(s.empNo) ? xl(()=>xStaff(s.empNo)) : '', [escapeHTML(s.name), escapeHTML(deptName(s.department)||'—'),
          r ? statusPill(r.status) : '<span class="hint">No record</span>', xMono(r && r.inTime ? r.inTime : '—'), xMono(r && r.outTime ? r.outTime : '—'),
          escapeHTML(r && r.shift ? r.shift.name : '—'), r && r.status==='P' && r.lateMin>g ? '<span class="late-flag">'+fmtMin(r.lateMin)+'</span>' : '—']);
      });
    return '<div class="stats">'+stat('Present', count('P'), 'teal')+stat('Late', late.length, late.length?'rose':'')+stat('Absent', count('A'), count('A')?'rose':'')+
      stat('Casual leave', count('CL'))+stat('Weekly off / holiday', count('WO')+count('H'))+'</div>'+
      xTable(['Staff','Department','Status','In','Out','Shift','Late'], rows, 'No staff.');
  }};
}
function xDays(title, list){
  return {title, build: ()=>{
    const byEmp = list.map(s=>{ const c = computeCycle(s.empNo); const m = {}; (c ? c.rows : []).forEach(r=>{ m[r.date] = r; }); return m; });
    const rows = allCycleDates().map(d=>{
      let p=0, a=0, l=0, work=0;
      byEmp.forEach(m=>{ const r = m[d]; if(!r || r.status==='WO' || r.status==='H') return; work++;
        if(r.status==='P'){ p++; if(r.lateMin>(r.shift ? (r.shift.allowedLateMin??15) : 15)) l++; } else if(r.status==='A') a++; });
      return xRow(xl(()=>xDay(d, list)), [xMono(fmtDate(d)+' '+dayName(d)), xMono(work ? Math.round(p/work*100)+'%' : '—'), xMono(p), xMono(a), xMono(l)]);
    });
    return xHint('Attendance % = present ÷ staff on record that day (weekly offs and holidays excluded). Click a day for everyone\'s punches.')+
      xTable(['Date','Attendance','Present','Absent','Late'], rows, 'No attendance in this pay cycle yet.');
  }};
}
/* payroll money: each figure opens the staff behind it */
function xPayroll(title, list){
  return {title, build: ()=>{
    const parts = [
      ['Gross salary', c=>c.emp.netSalary], ['Lateness / LOP deduction', c=>c.summary.totalDeduction], ['PF', c=>c.summary.pfDeduction],
      ['ESI', c=>c.summary.esiDeduction], ['Professional tax', c=>c.summary.ptDeduction], ['Other deduction', c=>c.summary.otherDeduction],
      ['Overtime pay', c=>c.summary.otPay], ['Net payable', c=>c.summary.finalNet],
    ];
    return xTable(['Figure','Total','Staff'], parts.map(([label, fn])=>{
      const n = list.filter(s=>{ const c = computeCycle(s.empNo); return c && fn(c)>0.004; }).length;
      return xRow(xl(()=>xRanked(label, list, fn, label, true)), [label, xMono(fmtMoney(xSum(list, fn))), xMono(n)]);
    }))+
    '<div class="section-title" style="margin-top:16px;">Deduction by unit</div>'+
    xTable(['Unit','Staff','Lateness / LOP','Statutory (PF/ESI/PT/other)','Total'], xGroup(list, s=>s.unitCode).map(([code, members])=>
      xRow(xl(()=>xRanked('Deduction · '+(unitName(code)||'No unit'), members, c=>c.summary.totalDeduction+c.summary.statutoryDeduction, 'Total deduction', true)),
        [escapeHTML(unitName(code)||'No unit'), xMono(members.length), xMono(fmtMoney(xSum(members, c=>c.summary.totalDeduction))),
         xMono(fmtMoney(xSum(members, c=>c.summary.statutoryDeduction))), xMono(fmtMoney(xSum(members, c=>c.summary.totalDeduction+c.summary.statutoryDeduction)))])));
  }};
}

function renderManagerOverview(){""")

# admin overview: cards, charts and tables become entry points
rep("""function renderAdminOverview(){
  const body = document.getElementById('adminBody');""", """function renderAdminOverview(){
  const body = document.getElementById('adminBody');
  explorerLinks = [];""")
rep("""  const attendanceSeries = dailyAttendanceSeries(scopedIds).map(x=>({label:fmtDate(x.date), value:x.pct}));""",
    """  const attendanceChart = attendanceByUnit(env.cycle.dates, scopedStaff, ATTENDANCE, UNITS);""")
rep('function miniBarChart(series, opts){', """function unitChartColour(code){
  const codes = [...new Set(UNITS.map(u=>u.code).concat(STAFF.map(s=>s.unitCode || '')))].sort();
  return 'var(--attendance-unit-'+(codes.indexOf(code)+1)+', var(--slate-soft))';
}
function unitAttendanceChart(chart, list){
  const month = new Date(env.cycle.end+'T12:00:00').toLocaleDateString('en-IN',{month:'long',year:'numeric'});
  return '<div class="attendance-cycle">'+escapeHTML(month+' cycle · '+env.cycle.label)+'</div>'+
    '<div class="attendance-scroll"><div class="attendance-columns">'+chart.series.map(day=>{
      const shortDate = new Date(day.date+'T12:00:00').toLocaleDateString('en-GB',{day:'2-digit',month:'short'});
      const breakdown = day.segments.map(s=>s.name+': '+s.present+'/'+s.total+' present ('+(s.pct==null?'no data':s.pct+'%')+')').join(' · ');
      const detail = env.cycle.label+' · '+fmtDate(day.date)+' · '+(day.pct==null?'No attendance data':day.pct+'% attendance')+' · '+breakdown;
      return '<div class="attendance-column" role="button" tabindex="0" aria-label="'+escapeAttr(detail)+'" title="'+escapeAttr(detail)+'"'+xl(()=>xDay(day.date,list))+'>'+
        '<div class="attendance-value mono">'+(day.pct==null?'—':day.pct+'%')+'</div>'+
        '<div class="attendance-plot"><div class="attendance-stack'+(day.pct==null?' no-data':day.pct===0?' zero-data':'')+'">'+
          day.segments.filter(s=>s.present>0).map(s=>'<div class="attendance-segment" style="height:'+s.contribution+'%;background:'+unitChartColour(s.code)+';"></div>').join('')+
        '</div></div><div class="attendance-date mono">'+escapeHTML(shortDate)+'</div></div>';
    }).join('')+'</div></div>'+
    '<div class="attendance-legend">'+chart.units.map(u=>'<span><i style="background:'+unitChartColour(u.code)+';"></i>'+escapeHTML(u.name)+'</span>').join('')+'</div>';
}
function unitAttendanceCalendar(list){
  const cal = attendanceCalendar(env.cycle.dates, list, ATTENDANCE, UNITS, todayISO());
  const head = env.cycle.dates.map((d,i)=>{
    const dt = new Date(d+'T12:00:00');
    const brk = i>0 && dt.getDate()===1 ? ' cal-break' : '';
    return '<th class="cal-day'+brk+'"><div class="mono">'+dt.getDate()+'</div><small>'+dt.toLocaleDateString('en-GB',{weekday:'short'})+'</small></th>';
  }).join('');
  const cellHtml = (c, unitList, label) => {
    if (c.status==='future') return '<td class="cal-cell cal-future">·</td>';
    if (c.status==='missing') return '<td class="cal-cell cal-missing" title="'+escapeAttr(label+' · '+fmtDate(c.date)+' · attendance not yet received')+'">—</td>';
    const offOnly = !c.present && !c.absent;
    const t = label+' · '+fmtDate(c.date)+' · Present '+c.present+' · Absent '+c.absent+(c.off?' · Off '+c.off:'');
    return '<td class="cal-cell'+(offOnly?' cal-off':'')+'" role="button" tabindex="0" title="'+escapeAttr(t)+'"'+xl(()=>xDay(c.date,unitList))+'>'+
      (offOnly?'<span class="cal-o">WO</span>':'<span class="cal-p mono">'+c.present+'</span><span class="cal-a mono">'+c.absent+'A</span>')+'</td>';
  };
  const row = (name, cells, unitList, cls) => '<tr class="'+(cls||'')+'"><th class="cal-unit">'+escapeHTML(name)+'</th>'+cells.map(c=>cellHtml(c,unitList,name)).join('')+'</tr>';
  return '<div class="tbl-scroll attendance-cal"><table class="cal-table"><thead><tr><th class="cal-unit">Unit</th>'+head+'</tr></thead><tbody>'+
    cal.rows.map(r=>row(r.name, r.cells, list.filter(s=>(s.unitCode||'')===r.code))).join('')+
    row('Total', cal.total, list, 'cal-total')+'</tbody></table></div>'+
    '<div class="attendance-legend"><span><i class="cal-lg-p"></i>Present</span><span><i class="cal-lg-a"></i>Absent</span><span><i class="cal-lg-m"></i>Not yet imported</span><span><i class="cal-lg-o"></i>Weekly off / holiday</span></div>';
}
function miniBarChart(series, opts){""")
rep("""    .map(x=>({label:x.s.name, value:x.cyc.summary.lateDays}));""",
    """    .map(x=>({label:x.s.name, value:x.cyc.summary.lateDays, empNo:x.s.empNo}));""")
rep("""      stat('Total staff', scopedStaff.length)+
      stat('Open tasks', openTasks)+
      stat('Pending leave requests', pendingLeave, pendingLeave>0?'rose':'')+
      stat('Total deduction (cycle)', fmtMoney(totalDeduction), totalDeduction>0.5?'rose':'')+
      stat('Rejected tasks to reassign', rejectedTasks, rejectedTasks>0?'rose':'')+
      stat('Reviews awaiting close', reviewsAwaiting, reviewsAwaiting>0?'rose':'')+
      stat('Staff with no Reporting Manager', noManager, noManager>0?'rose':'')+""",
    """      stat('Total staff', scopedStaff.length, '', xl(()=>xStaffTree('Total staff', scopedStaff, 'By unit, then department. Click a row to go deeper.')))+
      stat('Open tasks', openTasks, '', xl(()=>xTaskGroups('Open tasks', TASKS.filter(t=>t.status!=='Done' && scopedIds.has(t.assignedTo)), 'Every task not marked Done, by status.')))+
      stat('Pending leave requests', pendingLeave, pendingLeave>0?'rose':'', xl(()=>xLeaveList('Pending leave requests', LEAVES.filter(l=>l.status==='Pending' && scopedIds.has(l.empNo)))))+
      stat('Total deduction (cycle)', fmtMoney(totalDeduction), totalDeduction>0.5?'rose':'', xl(()=>xPayroll('Total deduction', scopedStaff)))+
      stat('Rejected tasks to reassign', rejectedTasks, rejectedTasks>0?'rose':'', xl(()=>xTaskList('Rejected tasks', TASKS.filter(t=>t.status==='Rejected' && scopedIds.has(t.assignedTo)))))+
      stat('Reviews awaiting close', reviewsAwaiting, reviewsAwaiting>0?'rose':'', xl(()=>xTaskList('Reviews awaiting close', TASKS.filter(t=>t.status==='Review' && scopedIds.has(t.assignedTo)))))+
      stat('Staff with no Reporting Manager', noManager, noManager>0?'rose':'', xl(()=>xStaffTree('No reporting manager', scopedStaff.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)), 'Set the manager in Staff Master (one by one, or select several and use the bulk bar).')))+""")
rep("""      '<div><div class="section-title">Daily attendance % (this cycle)</div>'+miniBarChart(attendanceSeries,{suffix:'%',max:100})+'</div>'+
      '<div><div class="section-title">Top late-comers</div>'+topList(topLate,{color:'var(--rose)'})+'</div>'+""",
    """      '<div class="attendance-panel"><div class="section-title">Daily attendance % (this cycle) <button class="x-more"'+xl(()=>xDays('Daily attendance', scopedStaff))+'>Explore ›</button></div>'+
        unitAttendanceChart(attendanceChart, scopedStaff)+'</div>'+
      '<div><div class="section-title">Top late-comers <button class="x-more"'+xl(()=>xRanked('Late-comers', scopedStaff, c=>c.summary.lateDays, 'Late instances', false))+'>All ›</button></div>'+
        topList(topLate,{color:'var(--rose)',links:topLate.map(x=>xl(()=>xStaff(x.empNo)))})+'</div>'+""")
rep("""    '<div class="section-title" style="margin-top:16px;">Payroll cost breakdown (this cycle)</div>'+
    stackedBar([
      {label:'Net payable', value:netTotal, color:'var(--teal)'},
      {label:'Lateness / LOP', value:lopTotal, color:'var(--rose)'},
      {label:'Statutory (PF/ESI/PT)', value:statTotal, color:'var(--amber)'},
    ])+""", """    '<div class="section-title" style="margin-top:16px;">Attendance calendar (this cycle) · '+escapeHTML(env.cycle.label)+'</div>'+unitAttendanceCalendar(scopedStaff)+
    '<div class="section-title" style="margin-top:16px;">Payroll cost breakdown (this cycle) <button class="x-more"'+xl(()=>xPayroll('Payroll cost', scopedStaff))+'>Explore ›</button></div>'+
    stackedBar([
      {label:'Net payable', value:netTotal, color:'var(--teal)', link:xl(()=>xRanked('Net payable', scopedStaff, c=>c.summary.finalNet, 'Net payable', true))},
      {label:'Lateness / LOP', value:lopTotal, color:'var(--rose)', link:xl(()=>xRanked('Lateness / LOP', scopedStaff, c=>c.summary.totalDeduction, 'Lateness / LOP', true))},
      {label:'Statutory (PF/ESI/PT)', value:statTotal, color:'var(--amber)', link:xl(()=>xRanked('Statutory', scopedStaff, c=>c.summary.statutoryDeduction, 'PF + ESI + PT + other', true))},
    ])+""")
rep("""    unitStats.map(x=>'<tr><td>'+x.u.name+'</td>""",
    """    unitStats.map(x=>'<tr class="clickable-row"'+xl(()=>xDeptTree(x.u.name, STAFF.filter(s=>s.unitCode===x.u.code)))+'><td>'+x.u.name+'</td>""")
rep("""    Object.entries(byDept).sort((a,b)=>b[1]-a[1]).map(([d,c])=>'<tr><td>'+deptName(d)+'</td>""",
    """    Object.entries(byDept).sort((a,b)=>b[1]-a[1]).map(([d,c])=>'<tr class="clickable-row"'+xl(()=>xStaffList(deptName(d)||'No department', scopedStaff.filter(s=>s.department===d)))+'><td>'+deptName(d)+'</td>""")
rep("""  renderTrendBox(adminUnitFilter==='ALL' ? {""", """  wireExplore(body, explorerLinks);
  renderTrendBox(adminUnitFilter==='ALL' ? {""")

# manager overview: same explorer, scoped to their reports (salary hidden)
rep("""  const body = document.getElementById('adminBody');
  const me = currentAdminAccount.username;""", """  const body = document.getElementById('adminBody');
  explorerLinks = [];
  const me = currentAdminAccount.username;""")
rep("""      stat('My reports', myReports.length)+
      stat('Present today', presentToday+' / '+myReports.length, 'teal')+
      stat('Pending leave approvals', pendingLeave.length, pendingLeave.length>0?'rose':'')+
      stat('Tasks awaiting review', tasksAwaitingReview.length, tasksAwaitingReview.length>0?'rose':'')+
      stat('Rejected tasks to reassign', rejectedTasks.length, rejectedTasks.length>0?'rose':'')+""",
    """      stat('My reports', myReports.length, '', xl(()=>xStaffList('My reports', myReports)))+
      stat('Present today', presentToday+' / '+myReports.length, 'teal', today ? xl(()=>xDay(today, myReports)) : '')+
      stat('Pending leave approvals', pendingLeave.length, pendingLeave.length>0?'rose':'', xl(()=>xLeaveList('Pending leave approvals', pendingLeave)))+
      stat('Tasks awaiting review', tasksAwaitingReview.length, tasksAwaitingReview.length>0?'rose':'', xl(()=>xTaskList('Tasks awaiting review', tasksAwaitingReview)))+
      stat('Rejected tasks to reassign', rejectedTasks.length, rejectedTasks.length>0?'rose':'', xl(()=>xTaskList('Rejected tasks', rejectedTasks)))+""")
rep("""    (todaySnapshot.map(({s,rec})=>'<tr><td>'+s.name+'</td>""",
    """    (todaySnapshot.map(({s,rec})=>'<tr class="clickable-row"'+xl(()=>xStaff(s.empNo))+'><td>'+s.name+'</td>""")
rep("""all happen there.</div>';
}""", """all happen there.</div>';
  wireExplore(body, explorerLinks);
}""")

# ── 29. passwords are at least 6 characters (the app also refuses the Staff Code itself) ──
rep("""if(!nw || nw.length < 4){ err.textContent = 'New password must be at least 4 characters.'; return; }""",
    """if(!nw || nw.length < 6){ err.textContent = 'New password must be at least 6 characters.'; return; }""")

# sanity: nothing left that points at demo data
# (the Selvantra Technologies credit is allowed only inside the sign-in screen, section 24)
_outside_auth = re.sub(r'function authShell\(kind, errorMsg\)\{.*?\nfunction wireAuthShell', '', script, flags=re.S)
for bad in ['DEMO_STAFF_ID', 'admin123', 'Selvantra', '2026-09-25']:
    if bad in _outside_auth:
        sys.exit('leftover: '+bad)

SHELL = '''<div class="wrap">
  <div class="topbar no-print">
    <div class="brand">
      <div class="brand-mark">WM</div>
      <div>
        <div class="brand-name">WestMed Payroll System</div>
        <div class="brand-sub mono">Pay cycle &middot; <select class="cycle-select" id="cycleSel"></select></div>
      </div>
    </div>
    <div style="display:flex; align-items:center; gap:10px;">
      <button class="iconbtn hidden" id="installAppBtn">Install app</button>
      <div class="roleswitch" id="roleSwitch">
        <button data-role="staff" class="active">Staff</button>
        <button data-role="admin">Admin</button>
      </div>
    </div>
  </div>

  <div id="staffView"></div>
  <div id="adminView" class="hidden"></div>
  <div id="modalRoot"></div>
</div>
<div class="sync-status hidden" id="hrSyncStatus"></div>'''


# ── 40. permission allowance: default 2h (admin-set in Payroll settings); usage over the
#        allowance is counted as the round-up tier (default 4h) with no deduction; minutes
#        beyond the tier are deducted per minute as before ──
rep('const DEFAULT_MONTHLY_PERMISSION_MIN = 240;',
    'function defaultPermMin(){ return Math.round(((PAYROLL_SETTINGS && PAYROLL_SETTINGS.defaultPermissionHours) ?? 2) * 60); }')
rep('DEFAULT_MONTHLY_PERMISSION_MIN', 'defaultPermMin()', 5)
rep("function staffMonthlyPermissionMin(emp){",
    """function permissionPoolMin(q){ const r = Math.round(((PAYROLL_SETTINGS && PAYROLL_SETTINGS.permissionRoundUpToHours) ?? 4) * 60); return q > 0 ? Math.max(q, r) : 0; }
function permissionDisplay(q, raw){ return raw <= q ? {raw, used: raw, remaining: q - raw} : {raw, used: permissionPoolMin(q), remaining: 0}; }
function staffMonthlyPermissionMin(emp){""")
rep("""  let permissionRemaining = monthlyPermissionMin;
  let clRemaining = monthlyCL;""", """  const permissionPool = permissionPoolMin(monthlyPermissionMin);
  let permissionRemaining = permissionPool;
  let permRoundNoted = false;
  let clRemaining = monthlyCL;""")
rep("""    row.permissionRemaining = permissionRemaining;
    row.clRemaining = clRemaining;""", """    const pdRow = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);
    if(!permRoundNoted && pdRow.raw > monthlyPermissionMin){
      permRoundNoted = true;
      row.note += ' · permission '+fmtMin(pdRow.raw)+' used — counted as '+fmtMin(pdRow.used);
    }
    row.permissionRemaining = pdRow.remaining;
    row.clRemaining = clRemaining;""")
rep("""  const summary = {""", """  const pdSum = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);
  const summary = {""")
rep("""    permissionRemaining, permissionUsed: monthlyPermissionMin - permissionRemaining,""",
    """    permissionRemaining: pdSum.remaining, permissionUsed: pdSum.used, permissionRawUsed: pdSum.raw,""")
rep("""  '<button class="btn" style="width:100%;margin-top:8px;" id="psSave">Save payroll settings</button>'+""",
    """  '<div class="section-title">Permission</div>'+
  '<div class="form-row"><label>Default permission hours per cycle</label><input id="psPermDefault" type="number" min="0" step="0.5" value="'+(p.defaultPermissionHours ?? 2)+'"></div>'+
  '<div class="form-row"><label>If exceeded, count as (hours)</label><input id="psPermRound" type="number" min="0" step="0.5" value="'+(p.permissionRoundUpToHours ?? 4)+'"></div>'+
  '<div class="form-row"><label><input type="checkbox" id="psPermApply"> Apply the default to all staff now</label></div>'+
  '<div class="hint">Usage over the allowance (e.g. 2h 7m) is counted as the round-up hours with no deduction; minutes beyond that are deducted per minute.</div>'+
  '<button class="btn" style="width:100%;margin-top:8px;" id="psSave">Save payroll settings</button>'+""")
rep("""    p.staffSalaryVisible = document.getElementById('psStaffSal').checked;""",
    """    p.staffSalaryVisible = document.getElementById('psStaffSal').checked;
    p.defaultPermissionHours = parseFloat(document.getElementById('psPermDefault').value) || 0;
    p.permissionRoundUpToHours = parseFloat(document.getElementById('psPermRound').value) || 0;
    if(document.getElementById('psPermApply').checked) STAFF.forEach(e=>{ e.monthlyPermissionHours = p.defaultPermissionHours; });""")


# ── 41. permission covers lateness only when a Permission request for that date was approved ──
rep("""  let permRoundNoted = false;""", """  let permRoundNoted = false;
  const approvedPermMin = approvedPermissionByDate(empNo);""")
rep("""function permissionDisplay(q, raw){""", """function approvedPermissionByDate(empNo){ const m = {}; (LEAVES||[]).forEach(l=>{ if(l.empNo===empNo && l.type==='Permission' && l.status==='Approved' && l.date) m[l.date] = (m[l.date]||0) + Math.round((parseFloat(l.hours)||1)*60); }); return m; }
function permissionCover(late, approvedToday, remaining){ return Math.max(0, Math.min(late, approvedToday||0, remaining)); }
function permissionDisplay(q, raw){""")
rep("""        const fromPerm = Math.min(late, permissionRemaining);""",
    """        const approvedToday = approvedPermMin[rec.date] || 0;
        const fromPerm = permissionCover(late, approvedToday, permissionRemaining);""")
rep("""            ? fromPerm+'m absorbed by permission, '+uncovered+'m deducted from pay'
            : uncovered+'m late deducted from pay (permission pool empty)';""",
    """            ? late+'m late - '+fromPerm+'m covered by approved permission ('+fmtMin(approvedToday)+'), '+uncovered+'m deducted from pay'
            : late+'m late - '+(approvedToday ? 'permission balance used up' : 'no approved permission')+', '+uncovered+'m deducted from pay';""")
rep("""          row.note = fromPerm+'m late fully absorbed by permission balance';""",
    """          row.note = late+'m late - covered by approved permission ('+fmtMin(approvedToday)+')';""")

# ── 30. standard earnings/deductions per staff + Unit 1 payslip (view / print A5 landscape / PDF) ──
rep("? grossPay*PAYROLL_SETTINGS.pf.rate/100 : 0;", "? pfBase(emp)*PAYROLL_SETTINGS.pf.rate/100 : 0;")
rep("""  const otherDeduction = emp.otherDeduction || 0;
  const statutoryDeduction = pfDeduction + esiDeduction + ptDeduction + otherDeduction;""",
"""  const adjustments = cycleAdjustments(emp, env.cycle.key);
  const otherDeduction = (emp.otherDeduction || 0) + adjustments.reduce((t,a)=>t+a.amount,0);
  const tdsDeduction = Number(emp.tds) || 0;
  const employer = statutory(emp, PAYROLL_SETTINGS);
  const statutoryDeduction = pfDeduction + esiDeduction + ptDeduction + otherDeduction + tdsDeduction;""")
rep("""    pfDeduction, esiDeduction, ptDeduction, otherDeduction, statutoryDeduction,
    otMinutesTotal, otPay,""", """    pfDeduction, esiDeduction, ptDeduction, otherDeduction, statutoryDeduction,
    tdsDeduction, adjustments, earnings: earningsLines(emp),
    employerPf: pfDeduction>0 ? employer.employerPf : 0, employerEsi: esiDeduction>0 ? employer.employerEsi : 0,
    otMinutesTotal, otPay,""")

# Details window: tab bar + new "Earnings & Deductions" tab (PF / ESI / other move here)
rep("""    '<div class="modal-body">'+
      '<div class="section-title" style="margin-top:0;">Contact details</div>'+""",
"""    '<div class="modal-body">'+
      '<div class="sd-tabs"><button type="button" class="active" data-sdtab="main">Contact &amp; bank</button><button type="button" data-sdtab="pay">Earnings &amp; Deductions</button></div>'+
      '<div id="sdTabMain">'+
      '<div class="section-title" style="margin-top:0;">Contact details</div>'+""")
rep("""      '<div class="form-grid">'+
        '<div class="form-row"><label><input type="checkbox" id="sdPf" '+((e.pfApplicable??false)?'checked':'')+'> PF applicable</label></div>'+
        '<div class="form-row"><label><input type="checkbox" id="sdEsi" '+((e.esiApplicable??false)?'checked':'')+'> ESI applicable</label></div>'+
      '</div>'+
      '<div class="form-row"><label>Other monthly deduction (₹) — TDS, loan recovery, etc.</label><input id="sdOtherDed" type="number" min="0" value="'+(e.otherDeduction||0)+'"></div>'+""", "")
rep("""      '<div class="error-text" id="sdError"></div>'+""",
"""      '</div>'+
      '<div id="sdTabPay" class="hidden">'+
        '<div class="form-grid">'+
          '<div class="form-row"><label>UAN No</label><input id="sdUan" class="mono" value="'+escapeAttr(e.uanNo||'')+'"></div>'+
          '<div class="form-row"><label>ESIC No</label><input id="sdEsic" class="mono" value="'+escapeAttr(e.esicNo||'')+'"></div>'+
        '</div>'+
        '<div class="section-title">Standard earnings (per month)</div>'+
        '<div id="sdEarnRows"></div>'+
        '<button type="button" class="iconbtn" id="sdEarnAdd">+ Add earning</button>'+
        '<div class="payslip-row total" style="margin-top:10px;"><span>Gross salary</span><span class="mono" id="sdEarnTotal"></span></div>'+
        '<div class="section-title">Standard deductions (per month)</div>'+
        '<div class="form-grid">'+
          '<div class="form-row"><label><input type="checkbox" id="sdPf" '+((e.pfApplicable??false)?'checked':'')+'> EPF applicable (on Basic)</label></div>'+
          '<div class="form-row"><label><input type="checkbox" id="sdEsi" '+((e.esiApplicable??false)?'checked':'')+'> ESI applicable</label></div>'+
        '</div>'+
        '<div class="form-grid">'+
          '<div class="form-row"><label>TDS (₹)</label><input id="sdTds" type="number" min="0" value="'+(Number(e.tds)||0)+'"></div>'+
          '<div class="form-row"><label>Others (₹) — loan recovery etc.</label><input id="sdOtherDed" type="number" min="0" value="'+(e.otherDeduction||0)+'"></div>'+
        '</div>'+
        '<div id="sdStatPreview" class="hint" style="margin-bottom:12px;"></div>'+
      '</div>'+
      '<div class="error-text" id="sdError"></div>'+""")
rep("""  document.getElementById('sdSubmit').onclick = ()=>{
    e.phone = document.getElementById('sdPhone').value.trim();""",
"""  let sdEarn = (Array.isArray(e.earnings) && e.earnings.length) ? e.earnings.map(x=>({label:x.label, amount:Number(x.amount)||0}))
    : [{label:'BASIC', amount:Number(e.netSalary)||0}, {label:'HRA', amount:0}];
  const sdReadEarn = ()=>{ document.querySelectorAll('#sdEarnRows .sd-earn').forEach((row,i)=>{
    sdEarn[i] = {label: row.querySelector('.sd-el').value.trim().toUpperCase(), amount: parseFloat(row.querySelector('.sd-ea').value)||0}; }); };
  const sdPreview = ()=>{
    const probe = {netSalary: e.netSalary, earnings: sdEarn, pfApplicable: document.getElementById('sdPf').checked, esiApplicable: document.getElementById('sdEsi').checked};
    const st = statutory(probe, PAYROLL_SETTINGS);
    document.getElementById('sdEarnTotal').textContent = fmtMoney(st.gross);
    document.getElementById('sdStatPreview').innerHTML = 'Employee: EPF '+fmtMoney(st.pf)+' · ESI '+fmtMoney(st.esi)+'<br>Employer contribution: EPF '+fmtMoney(st.employerPf)+' · ESI '+fmtMoney(st.employerEsi)+'<br>Extra deductions for one pay cycle only are added from Salary → Adjust.';
  };
  const sdRenderEarn = ()=>{
    document.getElementById('sdEarnRows').innerHTML = sdEarn.map((x,i)=>
      '<div class="form-grid sd-earn"><div class="form-row"><input class="sd-el" placeholder="e.g. BASIC" value="'+escapeAttr(x.label)+'"></div>'+
      '<div class="form-row" style="display:flex;gap:6px;"><input class="sd-ea mono" type="number" min="0" value="'+x.amount+'"><button type="button" class="iconbtn danger" data-earnrm="'+i+'">✕</button></div></div>').join('');
    document.querySelectorAll('#sdEarnRows input').forEach(inp=> inp.oninput = ()=>{ sdReadEarn(); sdPreview(); });
    document.querySelectorAll('[data-earnrm]').forEach(b=> b.onclick = ()=>{ sdReadEarn(); sdEarn.splice(+b.dataset.earnrm,1); sdRenderEarn(); });
    sdPreview();
  };
  document.getElementById('sdEarnAdd').onclick = ()=>{ sdReadEarn(); sdEarn.push({label:'', amount:0}); sdRenderEarn(); };
  document.getElementById('sdPf').onchange = sdPreview;
  document.getElementById('sdEsi').onchange = sdPreview;
  document.querySelectorAll('[data-sdtab]').forEach(b=> b.onclick = ()=>{
    document.querySelectorAll('[data-sdtab]').forEach(x=> x.classList.toggle('active', x===b));
    document.getElementById('sdTabMain').classList.toggle('hidden', b.dataset.sdtab!=='main');
    document.getElementById('sdTabPay').classList.toggle('hidden', b.dataset.sdtab!=='pay');
  });
  sdRenderEarn();
  document.getElementById('sdSubmit').onclick = ()=>{
    sdReadEarn();
    const cleanEarn = sdEarn.filter(x=> x.label && x.amount>0);
    e.earnings = cleanEarn;
    if(cleanEarn.length) e.netSalary = cleanEarn.reduce((t,x)=>t+x.amount,0);
    e.uanNo = document.getElementById('sdUan').value.trim();
    e.esicNo = document.getElementById('sdEsic').value.trim();
    e.tds = parseFloat(document.getElementById('sdTds').value) || 0;
    e.phone = document.getElementById('sdPhone').value.trim();""")

# View payslip → Next: Payslip
rep("""    '<div class="modal-body">'+ profileAndStats(result) + attendanceTable(result) +'</div>'+
  '</div></div>';
  document.getElementById('modalClose').onclick = ()=> modalRoot.innerHTML='';""",
"""    '<div class="modal-body">'+ profileAndStats(result) + attendanceTable(result) +
      '<div style="display:flex;justify-content:flex-end;margin-top:14px;"><button class="btn" id="psNext">Next — Payslip →</button></div></div>'+
  '</div></div>';
  document.getElementById('psNext').onclick = ()=> openPayslip(empNo);
  document.getElementById('modalClose').onclick = ()=> modalRoot.innerHTML='';""")

rep("""function renderAdminStaff(){""", """function payslipData(empNo){
  const result = computeCycle(empNo);
  const emp = findStaff(empNo) || result.emp;
  const slip = buildPayslip({emp, summary: result.summary, settings: PAYROLL_SETTINGS, rows: result.rows});
  const month = new Date(env.cycle.end+'T12:00:00').toLocaleDateString('en-IN',{month:'long'});
  const year = env.cycle.end.slice(0,4);
  const run = env.data.PAYROLL.run;
  return {emp, result, slip, monthLabel: month+' - '+year, fileMonth: month+'-'+year,
    payDate: run && run.finalized_at ? fmtDate(String(run.finalized_at).slice(0,10)) : '',
    period: fmtDate(env.cycle.start)+' to '+fmtDate(env.cycle.end)};
}
function psAmt(v){ return Math.round(Number(v)||0).toLocaleString('en-IN'); }
function payslipDocHTML(d){
  const s = d.slip, e = d.emp;
  const lines = Math.max(s.earnings.length, s.deductions.length);
  let body = '';
  for(let i=0;i<lines;i++){
    const er = s.earnings[i], dr = s.deductions[i];
    body += '<tr><td>'+(er?escapeHTML(er.label):'')+'</td><td class="num">'+(er?psAmt(er.amount):'')+'</td><td>'+(dr?escapeHTML(dr.label):'')+'</td><td class="num">'+(dr?psAmt(dr.amount):'')+'</td></tr>';
  }
  return '<div class="ps-doc">'+
    '<div class="ps-head"><img src="'+letterheadFor(e)+'" alt="WestMed Hospitals"></div>'+
    '<table class="ps-tbl">'+
      '<tr><th colspan="4" class="ps-title">Pay Slip for the month of '+escapeHTML(d.monthLabel)+'</th></tr>'+
      '<tr><th colspan="4" class="ps-sub">Employee ID - '+escapeHTML(e.empNo)+'</th></tr>'+
      '<tr><td class="lbl">Emp. Name</td><td>'+escapeHTML(e.name)+'</td><td class="lbl">Designation</td><td>'+escapeHTML(desgName(e.designation)||'')+'</td></tr>'+
      '<tr><td class="lbl">No. of working Days</td><td>'+s.workingDays+'</td><td class="lbl">Pay Date</td><td>'+escapeHTML(d.payDate)+'</td></tr>'+
      '<tr><td class="lbl">LOP</td><td>'+(s.lopDays?s.lopDays+' day(s)':'0')+'</td><td class="lbl">UAN No</td><td>'+escapeHTML(e.uanNo||'')+'</td></tr>'+
      '<tr><td class="lbl">Pay Period</td><td>'+escapeHTML(d.period)+'</td><td class="lbl">ESIC No</td><td>'+escapeHTML(e.esicNo||'')+'</td></tr>'+
      '<tr class="band"><td>EARNINGS</td><td class="num">Amount (Rs.)</td><td>DEDUCTIONS</td><td class="num">Amount (Rs.)</td></tr>'+
      body+
      '<tr class="band"><td>TOTAL</td><td class="num">'+psAmt(s.earningsSum)+'</td><td>TOTAL</td><td class="num">'+psAmt(s.deductionsSum)+'</td></tr>'+
      '<tr><td></td><td></td><td class="lbl">NET SALARY</td><td class="num strong">'+psAmt(s.net)+'</td></tr>'+
      '<tr class="band"><td colspan="4" class="center">Employer Contribution</td></tr>'+
      '<tr><td class="lbl">EPF</td><td class="num">'+psAmt(s.employerPf)+'</td><td class="lbl">ESI</td><td class="num">'+psAmt(s.employerEsi)+'</td></tr>'+
      '<tr class="band"><td colspan="2" class="center">Cost to Company</td><td colspan="2" class="center">'+psAmt(s.ctc)+'</td></tr>'+
      '<tr><td colspan="4" class="center foot">*This is a system generated Payslip and does not require Signature*</td></tr>'+
    '</table></div>';
}
function printPayslip(d){
  const w = window.open('', '_blank');
  if(!w){ alert('Allow pop-ups to print the payslip.'); return; }
  w.document.write('<!doctype html><html><head><title>Payslip '+escapeHTML(d.emp.empNo)+' '+escapeHTML(d.fileMonth)+'</title><style>'+PAYSLIP_PRINT_CSS+'</style></head><body>'+payslipDocHTML(d)+
    '<script>window.onload=function(){setTimeout(function(){window.print();},300);};<\\/script></body></html>');
  w.document.close();
}
async function payslipPDF(d){
  const s = d.slip, e = d.emp;
  const doc = new jsPDF({orientation:'landscape', unit:'mm', format:'a5'});
  const W = 210, M = 8;
  try {
    const img = await fetch(letterheadFor(e)).then(r=>r.blob()).then(b=> new Promise(res=>{ const fr = new FileReader(); fr.onload = ()=>res(fr.result); fr.readAsDataURL(b); }));
    doc.addImage(img, 'PNG', M+20, 5, W-2*M-40, 26);
  } catch(_){ doc.setFontSize(16); doc.text('WestMed Hospitals', W/2, 18, {align:'center'}); }
  const band = [255,242,0];
  const rows = [];
  const n = Math.max(s.earnings.length, s.deductions.length);
  for(let i=0;i<n;i++){ const er=s.earnings[i], dr=s.deductions[i]; rows.push([er?er.label:'', er?psAmt(er.amount):'', dr?dr.label:'', dr?psAmt(dr.amount):'']); }
  const B = (cells)=> cells.map(c=> typeof c==='object' ? Object.assign({}, c, {styles:Object.assign({fillColor:band, fontStyle:'bold'}, c.styles||{})}) : {content:c, styles:{fillColor:band, fontStyle:'bold'}});
  autoTable(doc, {
    startY: 33, margin:{left:M, right:M}, theme:'grid',
    styles:{fontSize:7.5, cellPadding:1.2, textColor:20, lineColor:40, lineWidth:0.2},
    columnStyles:{1:{halign:'center'}, 3:{halign:'center'}},
    body: [
      [{content:'Pay Slip for the month of '+d.monthLabel, colSpan:4, styles:{halign:'center', fontStyle:'bold', fontSize:9}}],
      [{content:'Employee ID - '+e.empNo, colSpan:4, styles:{halign:'center', fontStyle:'bold'}}],
      ['Emp. Name', e.name, 'Designation', desgName(e.designation)||''],
      ['No. of working Days', String(s.workingDays), 'Pay Date', d.payDate],
      ['LOP', s.lopDays?s.lopDays+' day(s)':'0', 'UAN No', e.uanNo||''],
      ['Pay Period', d.period, 'ESIC No', e.esicNo||''],
      B(['EARNINGS', {content:'Amount (Rs.)', styles:{halign:'center'}}, 'DEDUCTIONS', {content:'Amount (Rs.)', styles:{halign:'center'}}]),
      ...rows,
      B(['TOTAL', {content:psAmt(s.earningsSum), styles:{halign:'center'}}, 'TOTAL', {content:psAmt(s.deductionsSum), styles:{halign:'center'}}]),
      ['', '', {content:'NET SALARY', styles:{fontStyle:'bold'}}, {content:psAmt(s.net), styles:{fontStyle:'bold'}}],
      B([{content:'Employer Contribution', colSpan:4, styles:{halign:'center'}}]),
      ['EPF', psAmt(s.employerPf), 'ESI', psAmt(s.employerEsi)],
      B([{content:'Cost to Company', colSpan:2, styles:{halign:'center'}}, {content:psAmt(s.ctc), colSpan:2, styles:{halign:'center'}}]),
      [{content:'*This is a system generated Payslip and does not require Signature*', colSpan:4, styles:{halign:'center', fontStyle:'bold'}}],
    ],
  });
  doc.save('Payslip_'+e.empNo+'_'+d.fileMonth+'.pdf');
}
function openPayslip(empNo){
  const d = payslipData(empNo);
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal">'+
    '<div class="modal-head"><h3 style="font-size:15px;">Payslip — '+escapeHTML(d.emp.name)+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div class="ps-toolbar">'+
        '<label class="hint">Pay period <select id="psPeriod">'+env.cycles.map(c=>'<option value="'+c.key+'" '+(c.key===env.cycle.key?'selected':'')+'>'+c.label+'</option>').join('')+'</select></label>'+
        '<span class="spacer"></span>'+
        '<button class="iconbtn" id="psBack">← Back</button>'+
        '<button class="iconbtn" id="psPrint">Print (A5 landscape)</button>'+
        '<button class="btn" id="psPdf">Download PDF</button>'+
      '</div>'+
      (d.result.noAttendance?'<div class="note" style="margin-bottom:10px;">No attendance imported for this pay period yet — figures are the standard monthly amounts.</div>':'')+
      '<div class="ps-scroll">'+payslipDocHTML(d)+'</div>'+
    '</div>'+
  '</div></div>';
  document.getElementById('modalClose').onclick = ()=> modalRoot.innerHTML='';
  document.getElementById('modalBack').addEventListener('click', ev=>{ if(ev.target.id==='modalBack') modalRoot.innerHTML=''; });
  document.getElementById('psBack').onclick = ()=> openDrilldown(empNo);
  document.getElementById('psPrint').onclick = ()=> printPayslip(d);
  document.getElementById('psPdf').onclick = async (ev)=>{ ev.target.disabled = true; try { await payslipPDF(d); } finally { ev.target.disabled = false; } };
  document.getElementById('psPeriod').onchange = async (ev)=>{ await env.setCycle(ev.target.value); CYCLE_LABEL_JS = env.cycle.label; openPayslip(empNo); };
}
function openAdjust(empNo){
  const e = findStaff(empNo);
  const key = env.cycle.key;
  if(env.data.PAYROLL.run){ alert('This pay cycle is finalized. Reopen it on the Salary tab to change deductions.'); return; }
  let list = cycleAdjustments(e, key).map(a=>Object.assign({}, a));
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = '<div class="modal-back" id="modalBack"><div class="modal narrow">'+
    '<div class="modal-head"><h3 style="font-size:15px;">Extra deductions — '+escapeHTML(e.name)+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body"><div class="hint" style="margin-bottom:10px;">Only for '+escapeHTML(env.cycle.label)+'. Standard deductions stay in Staff Master → Details → Earnings &amp; Deductions.</div>'+
    '<div id="adjRows"></div><button type="button" class="iconbtn" id="adjAdd">+ Add deduction</button>'+
    '<button class="btn" style="width:100%;margin-top:14px;" id="adjSave">Save</button></div></div></div>';
  const read = ()=>{ document.querySelectorAll('#adjRows .adj-row').forEach((r,i)=>{ list[i] = {label: r.querySelector('.adj-l').value.trim(), amount: parseFloat(r.querySelector('.adj-a').value)||0, note: r.querySelector('.adj-n').value.trim()}; }); };
  const draw = ()=>{
    document.getElementById('adjRows').innerHTML = list.map((a,i)=>'<div class="adj-row form-grid">'+
      '<div class="form-row"><select class="adj-l">'+['Advance','Loan recovery','TDS','Others'].map(o=>'<option '+(a.label===o?'selected':'')+'>'+o+'</option>').join('')+'</select></div>'+
      '<div class="form-row" style="display:flex;gap:6px;"><input class="adj-a mono" type="number" min="0" placeholder="₹" value="'+(a.amount||'')+'"><button type="button" class="iconbtn danger" data-adjrm="'+i+'">✕</button></div>'+
      '<div class="form-row" style="grid-column:1/-1;"><input class="adj-n" placeholder="Note (optional)" value="'+escapeAttr(a.note||'')+'"></div></div>').join('') || '<div class="hint">No extra deductions this cycle.</div>';
    document.querySelectorAll('[data-adjrm]').forEach(b=> b.onclick = ()=>{ read(); list.splice(+b.dataset.adjrm,1); draw(); });
  };
  draw();
  document.getElementById('adjAdd').onclick = ()=>{ read(); list.push({label:'Advance', amount:0, note:''}); draw(); };
  document.getElementById('modalClose').onclick = ()=> modalRoot.innerHTML='';
  document.getElementById('adjSave').onclick = ()=>{
    read();
    const all = Object.assign({}, e.cycleAdjustments||{});
    const clean = list.filter(a=>a.amount>0);
    if(clean.length) all[key] = clean; else delete all[key];
    e.cycleAdjustments = all;
    modalRoot.innerHTML = '';
    renderAdmin();
  };
}

function renderAdminStaff(){""")

rep("""    '<td><button class="iconbtn" data-payslip="'+e.empNo+'">View payslip</button></td></tr>'""",
    """    '<td style="white-space:nowrap;"><button class="iconbtn" data-adjust="'+e.empNo+'">Adjust</button> <button class="iconbtn" data-payslip="'+e.empNo+'">View payslip</button></td></tr>'""")
rep("""/* ================= Reports ================= */""", """function bindAdjustButtons(){ document.querySelectorAll('[data-adjust]').forEach(btn=> btn.onclick = ()=> openAdjust(btn.dataset.adjust)); }
/* ================= Reports ================= */""")
_ps = "btn.onclick = ()=> openDrilldown(btn.dataset.payslip));"
rep(_ps, _ps+" bindAdjustButtons();", script.count(_ps))


# ── 42. module menu in the navy top bar (admin and staff workspaces); app version and last
#        release date/time in the top bar and on the sign-in screen (env.build, from package.json) ──
_shell_old = """<select class="cycle-select" id="cycleSel"></select></div>
      </div>
    </div>"""
assert SHELL.count(_shell_old) == 1, 'top bar patch failed'
SHELL = SHELL.replace(_shell_old, """<select class="cycle-select" id="cycleSel"></select><span class="app-version" id="appVersion"></span></div>
      </div>
    </div>
    <nav class="topnav" id="topNav" aria-label="Modules"></nav>""")
rep("""  '<div class="tabs">'+ tabs.map(t=>'<button data-tab="'+t+'" class="'+(adminTab===t?'active':'')+'">'+labels[t]+'</button>').join('') +'</div>'+
  '<div id="adminBody"></div>';
  adminView.querySelectorAll('.tabs button').forEach(b=> b.onclick = ()=>{ adminTab=b.dataset.tab; renderAdmin(); });""",
    """  '<div id="adminBody"></div>';
  setTopNav(tabs.map(t=>({key:t, label:labels[t]})), adminTab, key=>{ adminTab=key; renderAdmin(); });""")
rep("""    '<div class="tabs no-print">'+
      ['overview','ledger','tasks','leave'].concat(staffSalaryHidden() ? [] : ['payslip']).map(t=>'<button data-tab="'+t+'" class="'+(staffTab===t?'active':'')+'">'+
        ({overview:'Overview', ledger:(staffSalaryHidden() ? 'My Attendance' : 'My Shift & Salary'), tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t]+'</button>').join('')+
    '</div>'+
    '<div id="staffTabBody"></div>'+""", """    '<div id="staffTabBody"></div>'+""")
rep("""  staffView.querySelectorAll('.tabs button').forEach(b=> b.onclick = ()=>{ staffTab=b.dataset.tab; renderStaffDashboard(); });""",
    """  setTopNav(['overview','ledger','tasks','leave'].concat(staffSalaryHidden() ? [] : ['payslip']).map(t=>({key:t,
    label:({overview:'Overview', ledger:(staffSalaryHidden() ? 'My Attendance' : 'My Shift & Salary'), tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t]})),
    staffTab, key=>{ staffTab=key; renderStaffDashboard(); });""")
rep("""      '<footer class="auth-foot">&copy; 2026&ndash;2030 Selvantra Technologies &middot; <a href="https://selvantra.com" target="_blank" rel="noopener">selvantra.com</a></footer>'+""",
    """      '<footer class="auth-foot">&copy; 2026&ndash;2030 Selvantra Technologies &middot; <a href="https://selvantra.com" target="_blank" rel="noopener">selvantra.com</a>'+
        (versionText() ? '<div class="auth-version">'+escapeHTML(versionText())+'</div>' : '')+'</footer>'+""")

# ── 43. biometric punches are re-read before anything is counted (src/hrms/punches.js):
#        night shifts are paired across midnight (OUT = next morning's first punch), the morning
#        after a night is "off after night duty", and a single IN punch marked Absent is Present.
#        Every reader of attendance uses it: payroll engine, day view, calendar & chart, Shift
#        Planner, manager's today table. Stored punches are never changed.
#        General-shift staff who punch in 3+ hours after their shift start are measured against
#        the nearest other shift (e.g. Afternoon 14:00, Night 20:00). ──
rep("""  const records = att.records.filter(r=> r.date>=env.cycle.start && r.date<=env.cycle.end);""",
    """  const records = normalizePunches(att.records, {weeklyOff: emp.weeklyOff}).filter(r=> r.date>=env.cycle.start && r.date<=env.cycle.end);""")
rep("""    const pdRow = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);""",
    """    if(rec.punchNote) row.note = row.note ? row.note+' · '+rec.punchNote : rec.punchNote;
    const pdRow = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);""")
rep("""  if(isGeneralShift(own)) return own;""",
    """  if(isGeneralShift(own) && !(inMin > shiftStartMin(own) + 180)) return own;""")
rep("""    const byDate = {}; att.records.forEach(r=> byDate[r.date]=r);""",
    """    const byDate = {}; normalizePunches(att.records, {weeklyOff: s.weeklyOff}).forEach(r=> byDate[r.date]=r);""")
rep("""      const rec = ATTENDANCE[emp].records.find(r=>r.date===date);""",
    """      const rec = normalizePunches(ATTENDANCE[emp].records, {weeklyOff: (findStaff(emp)||{}).weeklyOff}).find(r=>r.date===date);""")
rep("""      const att = ATTENDANCE[id]; if(!att) return;
      const rec = att.records.find(r=>r.date===r0.date); if(!rec) return;""",
    """      const att = normAtt[id]; if(!att) return;
      const rec = att.records.find(r=>r.date===r0.date); if(!rec) return;""")
rep("""  return anyAtt.records.map(r0=>{""",
    """  const normAtt = normalizeAttendance(ATTENDANCE, [...scopedIds].map(id=> findStaff(id) || {empNo:id}));
  return anyAtt.records.map(r0=>{""")
rep("""  const todaySnapshot = myReports.map(s=>{ const att = ATTENDANCE[s.empNo]; const rec = att ? att.records.find(r=>r.date===today) : null; return {s, rec}; });""",
    """  const todaySnapshot = myReports.map(s=>{ const att = ATTENDANCE[s.empNo]; const rec = att ? normalizePunches(att.records, {weeklyOff: s.weeklyOff}).find(r=>r.date===today) : null; return {s, rec}; });""")
rep("""  const cal = attendanceCalendar(env.cycle.dates, list, ATTENDANCE, UNITS, todayISO());""",
    """  const cal = attendanceCalendar(env.cycle.dates, list, normalizeAttendance(ATTENDANCE, list), UNITS, todayISO());""")
rep("""  const attendanceChart = attendanceByUnit(env.cycle.dates, scopedStaff, ATTENDANCE, UNITS);""",
    """  const attendanceChart = attendanceByUnit(env.cycle.dates, scopedStaff, normalizeAttendance(ATTENDANCE, scopedStaff), UNITS);""")

# ── 44. Staff Master: weekly-off day per staff member (replaces the device's Sat/Sun weekly offs
#        for that person; read by src/hrms/punches.js) ──
rep("""<th>Shift Master</th><th>Net salary</th>""", """<th>Shift Master</th><th title="Weekly off day — when set, it replaces the Sat/Sun weekly offs from the biometric device for this person">Weekly off</th><th>Net salary</th>""")
rep("""      '<td><input class="editable mono" data-field="netSalary" value="'+e.netSalary+'" inputmode="numeric"></td>'+""",
    """      '<td><select class="editable" data-field="weeklyOff" style="min-width:110px;">'+
        [['','As device (Sat/Sun)'],['Sun','Sunday'],['Mon','Monday'],['Tue','Tuesday'],['Wed','Wednesday'],['Thu','Thursday'],['Fri','Friday'],['Sat','Saturday'],['Sat,Sun','Sat + Sun']]
          .concat(e.weeklyOff && !['','Sun','Mon','Tue','Wed','Thu','Fri','Sat','Sat,Sun'].includes(e.weeklyOff) ? [[e.weeklyOff, e.weeklyOff]] : [])
          .map(([v,l])=>'<option value="'+v+'" '+((e.weeklyOff||'')===v?'selected':'')+'>'+l+'</option>').join('')+
      '</select></td>'+
      '<td><input class="editable mono" data-field="netSalary" value="'+e.netSalary+'" inputmode="numeric"></td>'+""")

# ── 45. "Employee Punch Monitor" import reads its columns from the header row and checks each
#        value (src/hrms/punchMonitor.js): a day exported without the empty columns had put the last
#        punch time in the name ("17:57") and lost the punches. A time or number is never a name. ──
rep("""    let reportDate = null, headerSeen = false;
    for(const line of lines){
      const cells = parseCSVLine(line).map(c=>c.trim());
      if(!reportDate && /^date$/i.test(cells[0]||'')){
        const d = cells.slice(1).find(c=>parseDMonY(c));
        if(d) reportDate = parseDMonY(d);
        continue;
      }
      if(!headerSeen && /^sno/i.test(cells[0]||'')){ headerSeen = true; continue; }
      if(headerSeen){
        const code = cells[1];
        if(!code) continue;
        if(cells[3]) result.names[code] = cells[3];
        const punches = (cells[7]||'').split(',').map(p=>p.trim()).filter(Boolean);
        const status = mapAttStatusText(cells[9]) || (punches.length ? 'P' : 'A');
        if(!reportDate){ result.warnings.push('No report date found in the Punch Monitor header.'); continue; }
        const rec = {empNo: code, date: reportDate, status};
        if(punches.length){ rec.in = punches[0]; rec.out = punches[punches.length-1]; }
        result.records.push(rec);
      }
    }""", """    const pm = parsePunchMonitor(lines.map(parseCSVLine), {parseDate: parseDMonY, mapStatus: mapAttStatusText});
    result.records.push(...pm.records);
    Object.assign(result.names, pm.names);
    if(pm.warnings.length) result.warnings.push(pm.warnings[0]);""")
rep("""  if(!n || n===code) return '';""", """  if(!n || n===code || !looksLikeName(n)) return '';""")

# ── 46. attendance import merges instead of overwriting (mergeAttendanceRecord, src/hrms/punches.js):
#        staff registered on more than one unit's biometric device appear in each unit's file —
#        Present in one, "Not Present" in the other — and the last file imported used to win, erasing
#        real punches. Present in any file wins; IN = earliest, OUT = latest. Dates outside the loaded
#        pay cycle are read from the database first so they are merged too. ──
rep("""function commitAttendanceImport(records){
  let added=0, updated=0;
  records.forEach(r=>{
    if(!ATTENDANCE[r.empNo]) ATTENDANCE[r.empNo] = {primaryShift:null, records:[]};
    const list = ATTENDANCE[r.empNo].records;
    const existing = list.find(x=>x.date===r.date);
    if(existing){
      existing.status = r.status;
      if(r.in) existing.in = r.in; else delete existing.in;
      if(r.out) existing.out = r.out; else delete existing.out;
      updated++;
    } else {""", """async function commitAttendanceImport(records){
  let added=0, updated=0;
  // dates outside the loaded pay cycle: read what is already saved, so it is merged, not overwritten
  const stored = {};
  const outside = records.filter(r=> r.date < env.cycle.start || r.date > env.cycle.end);
  if(outside.length){
    const dates = outside.map(r=>r.date).sort();
    try {
      const rows = await env.existingAttendance([...new Set(outside.map(r=>r.empNo))], dates[0], dates[dates.length-1]);
      rows.forEach(x=>{ stored[x.empNo+'|'+x.date] = x; });
    } catch(e){
      alert('Could not read the attendance already saved for those dates, so nothing was imported. Please try again.');
      return;
    }
  }
  records.forEach(r=>{
    if(!ATTENDANCE[r.empNo]) ATTENDANCE[r.empNo] = {primaryShift:null, records:[]};
    const list = ATTENDANCE[r.empNo].records;
    let existing = list.find(x=>x.date===r.date);
    const saved = stored[r.empNo+'|'+r.date];
    if(!existing && saved){
      existing = {date: saved.date, status: saved.status};
      if(saved.in) existing.in = saved.in;
      if(saved.out) existing.out = saved.out;
      if(saved.permMin != null) existing.permMin = saved.permMin;
      list.push(existing);
    }
    if(existing){
      const m = mergeAttendanceRecord(existing, {date: r.date, status: r.status, in: r.in, out: r.out});
      existing.status = m.status;
      if(m.in) existing.in = m.in; else delete existing.in;
      if(m.out) existing.out = m.out; else delete existing.out;
      updated++;
    } else {""")

# ── 47. assign reporting managers straight from the Overview drill-down: "Staff with no Reporting
#        Manager" → unit → department / all staff lists get a manager picker per row and a bulk bar
#        (administrators only; saved like Staff Master). ──
rep("""      '<div style="margin-top:10px;"><button class="iconbtn"'+xl(()=>xStaffList('All '+list.length+' staff', list))+'>Show all '+list.length+' as one list ›</button></div>';
  }};
}
function xDeptTree(title, list){""", """      '<div style="margin-top:10px;"><button class="'+(opts && opts.assignManager ? 'btn' : 'iconbtn')+'"'+xl(()=>xStaffList('All '+list.length+' staff', list, '', opts))+'>'+(opts && opts.assignManager && !xIsManager() ? 'Assign reporting managers — all '+list.length+' ›' : 'Show all '+list.length+' as one list ›')+'</button></div>';
  }};
}
function xDeptTree(title, list, opts){""")
rep("""function xStaffTree(title, list, hint){""", """function xStaffTree(title, list, hint, opts){""")
rep("""    const rows = xGroup(list, s=>s.unitCode).map(([code, members])=> xRow(xl(()=>xDeptTree(unitName(code)||'No unit', members)), [""",
    """    const rows = xGroup(list, s=>s.unitCode).map(([code, members])=> xRow(xl(()=>xDeptTree(unitName(code)||'No unit', members, opts)), [""")
rep("""    const rows = xGroup(list, s=>s.department).map(([code, members])=> xRow(xl(()=>xStaffList(deptName(code)||'No department', members)), [""",
    """    const rows = xGroup(list, s=>s.department).map(([code, members])=> xRow(xl(()=>xStaffList(deptName(code)||'No department', members, '', opts)), [""")
rep("""      '<div style="margin-top:10px;"><button class="iconbtn"'+xl(()=>xStaffList(title+' · all staff', list))+'>Show all '+list.length+' as one list ›</button></div>';""",
    """      '<div style="margin-top:10px;"><button class="'+(opts && opts.assignManager ? 'btn' : 'iconbtn')+'"'+xl(()=>xStaffList(title+' · all staff', list, '', opts))+'>'+(opts && opts.assignManager && !xIsManager() ? 'Assign reporting managers — all '+list.length+' ›' : 'Show all '+list.length+' as one list ›')+'</button></div>';""")
rep("""function xStaffList(title, list, hint){
  return {title, build: ()=>{""", """function xStaffList(title, list, hint, opts){
  if(opts && opts.assignManager && !xIsManager()) return xAssignManagers(title, list, hint);
  return {title, build: ()=>{""")
rep("""function xStaffTree(title, list, hint, opts){""", """/* staff list where an administrator picks each person's reporting manager (or several at once) */
function xAssignManagers(title, list, hint){
  const picked = new Set();
  let savedMsg = '';
  const managers = ()=> STAFF.filter(m=>m.role==='Manager').sort((a,b)=>a.name.localeCompare(b.name));
  const options = (cur, selfEmp, blank)=> '<option value="">'+blank+'</option>'+
    managers().filter(m=>m.empNo!==selfEmp).map(m=>'<option value="'+escapeAttr(m.empNo)+'"'+(cur===m.empNo?' selected':'')+'>'+escapeHTML(m.name)+'</option>').join('');
  const node = {title, build: ()=>{
    const sorted = list.slice().sort((a,b)=>a.name.localeCompare(b.name));
    const left = sorted.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)).length;
    const rows = sorted.map(s=>{
      const ok = s.reportingManager && findStaff(s.reportingManager);
      return '<tr data-emp="'+escapeAttr(s.empNo)+'">'+
        '<td><input type="checkbox" class="am-pick" aria-label="Select '+escapeAttr(s.name)+'"'+(picked.has(s.empNo)?' checked':'')+'></td>'+
        '<td>'+xMono(s.empNo)+'</td><td>'+xStaffLink(s.empNo)+'</td>'+
        '<td>'+escapeHTML(deptName(s.department)||'—')+'</td><td>'+escapeHTML(desgName(s.designation)||'—')+'</td>'+
        '<td><select class="am-mgr" aria-label="Reporting manager for '+escapeAttr(s.name)+'" style="min-width:200px;">'+options(s.reportingManager||'', s.empNo, '— choose manager —')+'</select>'+
          (ok ? ' <span class="badge teal">Assigned</span>' : '')+'</td></tr>';
    }).join('');
    return xHint((hint ? hint+' ' : '')+'Pick a reporting manager for each person, or tick several and set them together. Changes save straight away.')+
      '<div class="ns-bulk-panel" style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">'+
        '<b class="am-count">'+picked.size+' ticked</b>'+
        '<select id="amBulkMgr" style="min-width:220px;padding:7px 10px;border:1px solid var(--line-strong);border-radius:8px;">'+options('', null, 'Set reporting manager…')+'</select>'+
        '<button class="btn sm" id="amApply">Set for ticked staff</button>'+
        '<button class="iconbtn" id="amAll">Tick all '+sorted.length+'</button>'+
        '<button class="iconbtn" id="amNone">Clear ticks</button>'+
        '<span class="hint" style="margin:0 0 0 auto;">'+(savedMsg ? escapeHTML(savedMsg)+' · ' : '')+left+' of '+sorted.length+' still without a manager</span>'+
      '</div>'+
      '<div class="tbl-scroll"><table class="narrow"><thead><tr><th></th><th>Code</th><th>Name</th><th>Department</th><th>Designation</th><th>Reporting manager</th></tr></thead><tbody>'+
        (rows || '<tr><td colspan="6" class="note">No staff.</td></tr>')+'</tbody></table></div>';
  }};
  node.wire = (root)=>{
    const assign = (emps, mgr)=>{
      let n = 0;
      emps.forEach(id=>{ const s = findStaff(id); if(s && id !== mgr){ s.reportingManager = mgr; n++; } });
      if(n){ xDirty = true; env.scheduleSync(); }
      const m = findStaff(mgr);
      savedMsg = n ? (m ? n+' set to '+m.name : n+' cleared') : '';
      renderExplorer();
    };
    root.querySelectorAll('tr[data-emp] .am-mgr').forEach(sel=> sel.onchange = ()=> assign([sel.closest('tr').dataset.emp], sel.value));
    root.querySelectorAll('tr[data-emp] .am-pick').forEach(cb=> cb.onchange = ()=>{
      const id = cb.closest('tr').dataset.emp; cb.checked ? picked.add(id) : picked.delete(id);
      const c = root.querySelector('.am-count'); if(c) c.textContent = picked.size+' ticked';
    });
    const all = root.querySelector('#amAll'); if(all) all.onclick = ()=>{ list.forEach(s=>picked.add(s.empNo)); renderExplorer(); };
    const none = root.querySelector('#amNone'); if(none) none.onclick = ()=>{ picked.clear(); renderExplorer(); };
    const apply = root.querySelector('#amApply');
    if(apply) apply.onclick = ()=>{
      const mgr = root.querySelector('#amBulkMgr').value;
      if(!picked.size){ alert('Tick the staff first.'); return; }
      if(!mgr){ alert('Choose the reporting manager to set.'); return; }
      assign([...picked], mgr); picked.clear(); renderExplorer();
    };
  };
  return node;
}
function xStaffTree(title, list, hint, opts){""")
rep("""  const close = ()=>{ explorerStack = []; modalRoot.innerHTML = ''; };""",
    """  const close = ()=>{ explorerStack = []; modalRoot.innerHTML = ''; if(xDirty){ xDirty = false; renderAdmin(); } };""")
rep("""  wireExplore(modalRoot, explorerLinks);
  document.getElementById('modalBack').scrollTop = 0;""", """  wireExplore(modalRoot, explorerLinks);
  if(node.wire) node.wire(modalRoot);
  document.getElementById('modalBack').scrollTop = 0;""")
rep("""let explorerStack = [];
let explorerLinks = [];""", """let explorerStack = [];
let explorerLinks = [];
let xDirty = false; // something was edited inside the explorer → refresh the page behind it on close""")
rep("""xl(()=>xStaffTree('No reporting manager', scopedStaff.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)), 'Set the manager in Staff Master (one by one, or select several and use the bulk bar).')))+""",
    """xl(()=>xStaffTree('No reporting manager', scopedStaff.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)), 'Open a unit to assign their reporting managers here.', {assignManager: true})))+""")

# ── 48. Shift Planner plans the whole pay cycle, and moves the plan through one file layout
#        (src/hrms/shiftPlan.js): administrators export / import one combined file (all units or
#        one unit), each reporting manager exports / imports their own staff and may plan from
#        today onward (database rule: migration 0021). A planned WO is that day's weekly off
#        (src/hrms/punches.js, opts.plan). ──
rep("""  manager: ['overview','tasks','leave'],""", """  manager: ['overview','planner','tasks','leave'],""")
rep("row.shiftOverridden = isOverridden(empNo, rec.date);", "row.shiftOverridden = !!shiftByCode(ROSTER[rosterKey(empNo, rec.date)]); // a planned WO is not a shift override")
rep("normalizePunches(att.records, {weeklyOff: emp.weeklyOff})", "normalizePunches(att.records, {weeklyOff: emp.weeklyOff, weeklyOffHistory: emp.weeklyOffHistory, plan: planFor(ROSTER, empNo)})")
rep("normalizeAttendance(ATTENDANCE, [...scopedIds].map(id=> findStaff(id) || {empNo:id}))", "normalizeAttendance(ATTENDANCE, [...scopedIds].map(id=> findStaff(id) || {empNo:id}), ROSTER)")
rep("normalizeAttendance(ATTENDANCE, list)", "normalizeAttendance(ATTENDANCE, list, ROSTER)")
rep("normalizeAttendance(ATTENDANCE, scopedStaff)", "normalizeAttendance(ATTENDANCE, scopedStaff, ROSTER)")
rep("normalizePunches(att.records, {weeklyOff: s.weeklyOff}).find(r=>r.date===today)", "normalizePunches(att.records, {weeklyOff: s.weeklyOff, weeklyOffHistory: s.weeklyOffHistory, plan: planFor(ROSTER, s.empNo)}).find(r=>r.date===today)")
PLANNER = r'''/* ---- Shift Planner ---- */
/* The whole pay cycle. Days with punches show the shift actually applied (red dot = late);
   today and later — and days not imported yet — show the plan: the Shift Planner entry, else the
   Staff Master shift, or WO on the Staff Master weekly-off day. Administrators plan anyone; a
   reporting manager plans their own staff from today onward. Export / Import carries the same
   plan in one .xlsx / .xls / .csv layout (src/hrms/shiftPlan.js). */
let plannerQuery = '';
function allCycleDates(){
  const s = new Set();
  Object.values(ATTENDANCE).forEach(a=> a.records.forEach(r=> s.add(r.date)));
  return [...s].filter(d=> d>=env.cycle.start && d<=env.cycle.end).sort();
}
function plannerIsManager(){ return !!(currentAdminAccount && currentAdminAccount.role==='manager'); }
function plannerStaff(){
  const base = plannerIsManager() ? STAFF.filter(s=>s.reportingManager===currentAdminAccount.username) : STAFF;
  return unitFilterStaff(base);
}
function plannerCanEdit(s, date){
  if(env.data.PAYROLL.run) return false;
  if(!plannerIsManager()) return true;
  return s.reportingManager===currentAdminAccount.username && date >= todayISO();
}
function plannerClass(code){ return ['planner-g','planner-s','planner-n','planner-x'][Math.max(0, SHIFT_MASTER.findIndex(x=>x.code===code)) % 4]; }
function setPlan(emp, date, code){
  const key = rosterKey(emp.empNo, date);
  if(code === defaultPlanCode(emp, date)) delete ROSTER[key]; else ROSTER[key] = code;
}
function renderShiftPlanner(){
  const body = document.getElementById('adminBody');
  const dates = env.cycle.dates;
  const today = todayISO();
  const isMgr = plannerIsManager();
  const locked = !!env.data.PAYROLL.run;
  const filteredStaff = plannerStaff().filter(e=> (e.name+e.empNo+deptName(e.department)).toLowerCase().includes(plannerQuery.toLowerCase()));

  const head = '<th class="mono">Code</th><th>Name</th><th title="Regular weekly off (Staff Master)">Weekly off</th>'+dates.map((d, i)=>{
    const day = new Date(d+'T00:00:00');
    const isSun = day.getDay()===0;
    const mon = (i===0 || day.getDate()===1) ? '<div style="font-size:9.5px;font-weight:600;">'+day.toLocaleDateString('en-IN',{month:'short'})+'</div>' : '';
    return '<th class="mono" style="text-align:center;'+(isSun?'color:var(--rose);':'')+(d===today?'background:var(--teal-soft, #e6f6f4);':'')+'" title="'+d+' '+dayName(d)+'">'+mon+day.getDate()+'</th>';
  }).join('');

  const rows = filteredStaff.map(s=>{
    const att = ATTENDANCE[s.empNo];
    const byDate = {};
    if(att) normalizePunches(att.records, {weeklyOff: s.weeklyOff, weeklyOffHistory: s.weeklyOffHistory, plan: planFor(ROSTER, s.empNo)}).forEach(r=> byDate[r.date]=r);
    const cells = dates.map(d=>{
      const rec = byDate[d];
      const editable = plannerCanEdit(s, d);
      const lockNote = locked ? 'This pay cycle is finalized' : (isMgr && d < today ? 'Past day — only an administrator can change it' : '');
      if(rec && rec.status==='P'){
        const inMin = toMin(rec.in);
        const sh = effectiveShift(s.empNo, d, inMin);
        const overridden = isOverridden(s.empNo, d);
        const late = Math.max(0, inMin - shiftStartMin(sh));
        const grace = sh.allowedLateMin ?? 15;
        return '<td style="text-align:center;">'+
          '<button class="planner-cell '+plannerClass(sh.code)+(overridden?' planner-override':'')+(editable?'':' planner-locked')+'" data-emp="'+s.empNo+'" data-date="'+d+'" data-mode="actual"'+(editable?'':' disabled')+' title="'+escapeAttr(sh.name+(late>grace?' — '+late+'m late':'')+(lockNote?' · '+lockNote:''))+'">'+
            sh.letter+(late>grace?'<span class="planner-late-dot"></span>':'')+
          '</button></td>';
      }
      if(rec && d < today){
        const label = ({WO:'WO',A:'A',CL:'CL'})[rec.status]||rec.status;
        return '<td class="mono" style="text-align:center;color:var(--slate-soft);font-size:11px;">'+label+'</td>';
      }
      const code = plannedCode(ROSTER, s, d);
      if(!code) return '<td class="mono" style="text-align:center;color:var(--slate-soft);">—</td>';
      const overridden = isOverridden(s.empNo, d);
      const sh = shiftByCode(code);
      const title = (code===PLAN_OFF ? 'Weekly off' : (sh ? sh.name : code))+' (planned'+(overridden?' in Shift Planner':' — Staff Master default')+')'+(lockNote?' · '+lockNote:'');
      return '<td style="text-align:center;">'+
        '<button class="planner-cell planner-plan '+(code===PLAN_OFF?'planner-off':plannerClass(code))+(overridden?' planner-override':'')+(editable?'':' planner-locked')+'" data-emp="'+s.empNo+'" data-date="'+d+'" data-mode="plan"'+(editable?'':' disabled')+' title="'+escapeAttr(title)+'">'+
          (code===PLAN_OFF ? 'WO' : (sh ? sh.letter : code))+
        '</button></td>';
    }).join('');
    const wo = weeklyOffOn(s.weeklyOff, s.weeklyOffHistory, today) || '';
    const next = (s.weeklyOffHistory || []).filter(h=>h.from > today).sort((a,b)=> a.from < b.from ? -1 : 1)[0];
    const woText = '<span class="mono">'+(wo||'—')+'</span>'+(next ? '<div class="hint" style="margin:0;font-size:10.5px;">→ '+(next.days||'none')+' from '+fmtDate(next.from)+'</div>' : '');
    const woCell = plannerCanEditWeeklyOff(s)
      ? '<button class="plan-wo-btn" data-emp="'+s.empNo+'" title="Change '+escapeAttr(s.name)+'\'s weekly off from a date">'+woText+'</button>'
      : '<span title="Weekly off today">'+woText+'</span>';
    return '<tr><td class="mono">'+s.empNo+'</td><td>'+s.name+'</td><td>'+woCell+'</td>'+cells+'</tr>';
  }).join('');

  const scope = isMgr ? 'your '+filteredStaff.length+' staff' : (adminUnitFilter==='ALL' ? 'all units' : unitName(adminUnitFilter));
  body.innerHTML = ''+
  '<div class="emp-toolbar">'+
    '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">'+
      '<input class="search" id="plannerSearch" placeholder="Search staff..." value="'+escapeAttr(plannerQuery)+'" />'+
      '<span class="hint" style="margin:0;">'+escapeHTML(env.cycle.label)+' · choose another cycle (like the upcoming one) at the top</span>'+
    '</div>'+
    '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">'+
      '<button class="btn sm" id="planExportBtn" title="Excel: one sheet per reporting manager, a drop-down of shifts and WO in every day, everything else locked">Export plan (.xlsx)</button>'+
      '<button class="iconbtn" id="planExportXlsBtn" title="Excel 97-2003: same sheets, without the drop-down and locking">.xls</button>'+
      '<button class="iconbtn" id="planExportCsvBtn" title="One table, all staff">.csv</button>'+
      '<button class="btn sm" id="planImportBtn"'+(locked?' disabled title="This pay cycle is finalized"':'')+'>Import plan</button>'+
    '</div>'+
  '</div>'+
  '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:11.5px;color:var(--slate);margin:4px 0 10px;">'+
    activeOnly(SHIFT_MASTER).map(sm=>'<span class="planner-cell '+plannerClass(sm.code)+'" style="pointer-events:none;">'+sm.letter+'</span> '+sm.name+' &nbsp;').join('')+
    '<span class="planner-cell planner-plan planner-off" style="pointer-events:none;">WO</span> Weekly off'+
  '</div>'+
  '<div class="tbl-scroll"><table class="narrow"><thead><tr>'+head+'</tr></thead><tbody>'+
    (rows || '<tr><td colspan="'+(dates.length+3)+'" class="note">'+(isMgr ? 'No staff report to you yet.' : 'No staff.')+'</td></tr>')+
  '</tbody></table></div>'+
  '<div class="footnote">Showing '+escapeHTML(scope)+'. Solid badges are days already worked: the shift applied, with a red dot when late. Lighter badges are the plan for today and later — click a day to choose its shift or <b>WO</b> (weekly off). The Weekly off column is each person\'s weekly off today — click it to change it from a date (earlier days keep the old one); a WO set on a single day counts as that day\'s weekly off. '+
    'With nothing planned, the Staff Master shift applies (WO on the Staff Master weekly-off day); a gold ring marks a Shift Planner entry. '+
    (isMgr ? 'You can plan your own staff from today onward. ' : 'Administrators can change any day until the cycle\'s salary is finalized. ')+
    'To plan a whole cycle at once: <b>Export plan</b>, fill in the days, then <b>Import plan</b>. The Excel (.xlsx) file has a sheet per reporting manager, a drop-down of shifts and WO in every day, and everything except the day cells locked; .xls and .csv carry the same columns.</div>';

  document.getElementById('plannerSearch').oninput = (e)=>{ plannerQuery = e.target.value; renderShiftPlanner(); refocusSearch('plannerSearch'); };
  document.getElementById('planExportBtn').onclick = ()=> exportShiftPlan('xlsx');
  document.getElementById('planExportXlsBtn').onclick = ()=> exportShiftPlan('xls');
  document.getElementById('planExportCsvBtn').onclick = ()=> exportShiftPlan('csv');
  body.querySelectorAll('.plan-wo-btn').forEach(b=> b.onclick = ()=>{ const s = findStaff(b.dataset.emp); if(s) openWeeklyOffDialog(s); });
  document.getElementById('planImportBtn').onclick = ()=> openShiftPlanImport();
  body.querySelectorAll('.planner-cell[data-emp]').forEach(btn=>{
    btn.onclick = ()=>{
      if(env.data.PAYROLL.run){ alert('This pay cycle is finalized. Reopen it on the Salary tab to change shifts.'); return; }
      const emp = findStaff(btn.dataset.emp), date = btn.dataset.date;
      if(!emp || !plannerCanEdit(emp, date)) return;
      openPlanPicker(btn, emp, date, btn.dataset.mode);
    };
  });
}

/* weekly off from a date: the reporting manager (own staff, today or later) or an administrator
   (any date) changes it from an effective date; days before it keep the old weekly off */
function plannerCanEditWeeklyOff(s){
  if(!plannerIsManager()) return true;
  return s.reportingManager===currentAdminAccount.username;
}
const WEEKLY_OFF_CHOICES = [['','As device (Sat/Sun)'],['Sun','Sunday'],['Mon','Monday'],['Tue','Tuesday'],['Wed','Wednesday'],['Thu','Thursday'],['Fri','Friday'],['Sat','Saturday'],['Sat,Sun','Sat + Sun']];
function openWeeklyOffDialog(emp){
  const isMgr = plannerIsManager();
  const today = todayISO();
  const changes = (emp.weeklyOffHistory || []).slice().sort((a,b)=> a.from < b.from ? -1 : 1);
  const label = (d)=> d ? d : 'As device (Sat/Sun)';
  const canRemove = (h)=> !isMgr || h.from >= today;
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal narrow">'+
    '<div class="modal-head"><h3 style="font-size:15px;">Weekly off — '+escapeHTML(emp.name)+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div class="hint" style="margin-bottom:8px;">Today: <b>'+escapeHTML(label(weeklyOffOn(emp.weeklyOff, emp.weeklyOffHistory, today)))+'</b>. A change applies from its date onward; days before it keep the old weekly off. A shift or WO set on a single day in the planner still wins.</div>'+
      '<table class="narrow"><thead><tr><th>From</th><th>Weekly off</th><th></th></tr></thead><tbody>'+
        '<tr><td class="hint">The start (Staff Master)</td><td>'+escapeHTML(label(emp.weeklyOff||''))+'</td><td></td></tr>'+
        changes.map(h=>'<tr><td class="mono">'+fmtDate(h.from)+' '+dayName(h.from)+'</td><td>'+escapeHTML(label(h.days))+'</td><td>'+
          (canRemove(h) ? '<button class="iconbtn danger" data-wo-rm="'+h.from+'">Remove</button>' : '')+'</td></tr>').join('')+
      '</tbody></table>'+
      '<div class="section-title" style="margin-top:12px;">Change from a date</div>'+
      '<div class="form-grid">'+
        '<div class="form-row"><label>New weekly off</label><select id="woDays">'+WEEKLY_OFF_CHOICES.map(([v,l])=>'<option value="'+v+'">'+l+'</option>').join('')+'</select></div>'+
        '<div class="form-row"><label>Effective from</label><input type="date" id="woFrom" value="'+today+'"'+(isMgr ? ' min="'+today+'"' : '')+'></div>'+
      '</div>'+
      (isMgr ? '<div class="hint">As reporting manager you can set a change from today onward.</div>' : '')+
      '<button class="btn" id="woSave" style="width:100%;margin-top:10px;">Save</button>'+
    '</div>'+
  '</div></div>';
  const close = ()=>{ modalRoot.innerHTML=''; };
  document.getElementById('modalClose').onclick = close;
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
  const after = ()=>{ renderShiftPlanner(); openWeeklyOffDialog(findStaff(emp.empNo) || emp); };
  document.getElementById('woSave').onclick = async ()=>{
    const days = document.getElementById('woDays').value;
    const from = document.getElementById('woFrom').value;
    if(!/^\d{4}-\d{2}-\d{2}$/.test(from)){ alert('Choose the date the new weekly off starts.'); return; }
    if(isMgr && from < today){ alert('As reporting manager you can set a change from today onward.'); return; }
    const btn = document.getElementById('woSave'); btn.disabled = true; btn.textContent = 'Saving…';
    try{ await env.setWeeklyOff(emp.empNo, days, from); after(); }
    catch(err){ btn.disabled = false; btn.textContent = 'Save'; alert('Could not save: '+((err && err.message) || err)); }
  };
  modalRoot.querySelectorAll('[data-wo-rm]').forEach(b=> b.onclick = async ()=>{
    if(!confirm('Remove the weekly-off change from '+fmtDate(b.dataset.woRm)+'?')) return;
    try{ await env.removeWeeklyOff(emp.empNo, b.dataset.woRm); after(); }
    catch(err){ alert('Could not remove: '+((err && err.message) || err)); }
  });
}

/* the day picker: every shift the person may work, WO (weekly off) for planned days, and
   "remove planner entry" when one is set */
const WEEKDAYS_SHORT = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
function closePlanPicker(){
  const el = document.getElementById('planPicker'); if(el) el.remove();
  document.removeEventListener('mousedown', planPickerOutside, true);
  document.removeEventListener('keydown', planPickerKey, true);
}
function planPickerOutside(e){ const el = document.getElementById('planPicker'); if(el && !el.contains(e.target)) closePlanPicker(); }
function planPickerKey(e){ if(e.key==='Escape') closePlanPicker(); }
function openPlanPicker(btn, emp, date, mode){
  closePlanPicker();
  const key = rosterKey(emp.empNo, date);
  const actual = mode==='actual';
  const def = defaultPlanCode(emp, date);
  const current = actual ? (shiftByCode(ROSTER[key]) ? ROSTER[key] : '') : plannedCode(ROSTER, emp, date);
  const opts = activeOnly(SHIFT_MASTER).filter(sh=>shiftAllowedFor(sh, emp)).map(sh=>({code: sh.code, label: sh.letter, text: sh.name+' · '+sh.start+'–'+sh.end}));
  if(!actual) opts.push({code: PLAN_OFF, label: 'WO', text: 'Weekly off (day off)'});
  const el = document.createElement('div');
  el.id = 'planPicker'; el.className = 'plan-picker'; el.setAttribute('role', 'menu');
  el.innerHTML = '<div class="plan-picker-head">'+escapeHTML(emp.name)+' · '+fmtDate(date)+' '+dayName(date)+(actual?' · worked':'')+'</div>'+
    opts.map(o=>'<button role="menuitem" data-code="'+o.code+'" class="'+(o.code===current?'active':'')+'">'+
      '<span class="planner-cell '+(o.code===PLAN_OFF?'planner-plan planner-off':plannerClass(o.code))+'" style="pointer-events:none;">'+o.label+'</span> '+escapeHTML(o.text)+
      (!actual && o.code===def ? ' <span class="hint" style="margin:0;">(default)</span>' : '')+'</button>').join('')+
    (ROSTER[key] ? '<button role="menuitem" data-code="__clear" class="plan-picker-clear">Remove planner entry — back to '+(actual?'the automatic shift':'the default')+'</button>' : '');
  root.appendChild(el);
  const r = btn.getBoundingClientRect();
  const h = el.offsetHeight, w = el.offsetWidth;
  el.style.top = Math.max(8, (r.bottom + 4 + h > window.innerHeight) ? r.top - h - 4 : r.bottom + 4)+'px';
  el.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8))+'px';
  el.querySelectorAll('[data-code]').forEach(b=> b.onclick = ()=>{
    const code = b.dataset.code;
    if(code==='__clear') delete ROSTER[key];
    else if(actual) ROSTER[key] = code;
    else setPlan(emp, date, code);
    closePlanPicker();
    renderShiftPlanner();
  });
  const first = el.querySelector('button.active') || el.querySelector('button'); if(first) first.focus();
  setTimeout(()=>{ document.addEventListener('mousedown', planPickerOutside, true); document.addEventListener('keydown', planPickerKey, true); });
}

function saveBytes(filename, data, mime){
  const blob = new Blob([data], {type: mime});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; document.body.appendChild(a); a.click();
  document.body.removeChild(a); setTimeout(()=> URL.revokeObjectURL(url), 1000);
}
function planScopeLabel(){
  if(plannerIsManager()) return 'Staff of '+currentAdminAccount.name;
  return adminUnitFilter==='ALL' ? 'All units' : (unitName(adminUnitFilter) || adminUnitFilter);
}
async function exportShiftPlan(kind){
  try{
    const f = await import('./shiftPlanFile.js');
    const scope = planScopeLabel();
    const opts = {cycle: env.cycle, staff: plannerStaff(), roster: ROSTER, shifts: SHIFT_MASTER,
      names: {unit: unitName, designation: desgName, manager: (c)=>{ const m = findStaff(c); return m ? m.name : ''; }},
      exportedAt: new Date().toISOString(), exportedBy: currentAdminAccount.name, scope};
    const name = 'Shift-plan_'+env.cycle.start+'_to_'+env.cycle.end+'_'+scope.replace(/[^A-Za-z0-9]+/g,'-').replace(/^-|-$/g,'');
    if(kind==='csv') saveBytes(name+'.csv', '\ufeff'+f.writePlanCsv(buildPlanSheet(opts)), 'text/csv;charset=utf-8;');
    else if(kind==='xls') saveBytes(name+'.xls', f.writePlanXls(buildPlanBook(opts)), 'application/vnd.ms-excel');
    else saveBytes(name+'.xlsx', f.writePlanXlsx(buildPlanBook(opts), {choices: planChoices(activeOnly(SHIFT_MASTER))}), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  }catch(err){ alert('Could not export the shift plan: '+((err && err.message) || err)); }
}
function openShiftPlanImport(){
  if(env.data.PAYROLL.run){ alert('This pay cycle is finalized. Reopen it on the Salary tab to change shifts.'); return; }
  const isMgr = plannerIsManager();
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal">'+
    '<div class="modal-head"><h3 style="font-size:15px;">Import shift plan — '+escapeHTML(env.cycle.label)+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div class="hint" style="margin-bottom:10px;">Upload the file from <b>Export plan</b> after filling in the days (.xlsx, .xls or .csv) — every reporting-manager sheet is read. Rows are matched on the staff <b>Code</b> (and its name must match); a blank day stays as it is; only the day cells are read'+(isMgr ? '' : ', plus the Reporting Manager column (a blank cell keeps the current manager)')+'. '+
        (isMgr ? 'Only your own staff are read, from today onward.' : 'You can upload the combined file for every unit, or a manager\'s file.')+
        ' Nothing is saved until you confirm the preview.</div>'+
      '<div class="form-row"><label>Shift plan file</label><input type="file" id="planImportFile" accept=".xlsx,.xls,.csv"></div>'+
      '<div id="planImportPreview" style="margin-top:12px;"></div>'+
    '</div>'+
  '</div></div>';
  const close = ()=>{ modalRoot.innerHTML=''; };
  document.getElementById('modalClose').onclick = close;
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
  document.getElementById('planImportFile').addEventListener('change', async (e)=>{
    const file = e.target.files[0]; if(!file) return;
    const box = document.getElementById('planImportPreview');
    box.innerHTML = '<div class="hint">Reading '+escapeHTML(file.name)+'…</div>';
    try{
      const f = await import('./shiftPlanFile.js');
      const read = readPlanBook(f.readPlanBookFile(await file.arrayBuffer(), file.name), {cycle: env.cycle});
      let meta = {}, metaNote = '';
      try{ meta = await env.rosterMeta(env.cycle.start, env.cycle.end); }catch(err){ metaNote = 'Could not check for changes made since the export: '+((err && err.message) || err); }
      const staffByCode = new Map();
      (env.data.SUSPENDED_STAFF||[]).forEach(s=> staffByCode.set(s.empNo, Object.assign({}, s, {active:false})));
      STAFF.forEach(s=> staffByCode.set(s.empNo, s));
      const me = currentAdminAccount.username;
      const result = planChanges(read, {cycle: env.cycle, staffByCode, roster: ROSTER, rosterMeta: meta, shifts: SHIFT_MASTER,
        canEdit: (s)=> !isMgr || s.reportingManager===me, isAdmin: !isMgr, today: todayISO(), finalized: !!env.data.PAYROLL.run,
        allowedFor: (sh, s)=> shiftAllowedFor(sh, s)});
      showShiftPlanPreview(box, result, metaNote, file.name);
    }catch(err){
      box.innerHTML = '<div class="note" style="color:var(--rose);">Could not read '+escapeHTML(file.name)+': '+escapeHTML((err && err.message) || String(err))+'</div>';
    }
  });
}
function planCodeLabel(code){
  if(!code) return '—';
  if(code===PLAN_OFF) return 'WO';
  const sh = shiftByCode(code); return sh ? sh.letter : code;
}
function showShiftPlanPreview(box, r, metaNote, fileName){
  const rowsFor = (list, withWhen)=> list.slice(0, 300).map(c=>'<tr><td class="mono">'+escapeHTML(c.empNo)+'</td><td>'+escapeHTML(c.name)+'</td><td class="mono">'+fmtDate(c.date)+' '+dayName(c.date)+'</td>'+
    '<td class="mono">'+planCodeLabel(c.from)+' → <b>'+planCodeLabel(c.to)+'</b>'+(c.clear?' <span class="hint" style="margin:0;">(default)</span>':'')+'</td>'+
    (withWhen ? '<td class="mono">'+escapeHTML(new Date(c.changedAt).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'numeric',minute:'2-digit'}))+'</td>' : '')+'</tr>').join('');
  const errRows = r.errors.slice(0, 300).map(e=>'<tr><td class="mono">'+(e.sheet ? escapeHTML(e.sheet)+' · ' : '')+(e.line||'')+'</td><td class="mono">'+escapeHTML(e.empNo||'')+'</td><td class="mono">'+(e.date?fmtDate(e.date):'')+'</td><td>'+escapeHTML(e.message)+'</td></tr>').join('');
  const staffChanged = new Set(r.changes.map(c=>c.empNo)).size;
  const fatal = !r.changes.length && !r.conflicts.length;
  box.innerHTML = ''+
    '<div class="ns-bulk-panel" style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;">'+
      '<b>'+r.changes.length+' day'+(r.changes.length===1?'':'s')+' change for '+staffChanged+' staff</b>'+
      '<span class="hint" style="margin:0;">'+r.staffCount+' staff read · '+r.unchanged+' days already as planned'+
        (r.errors.length ? ' · <span style="color:var(--rose);">'+r.errors.length+' problem'+(r.errors.length===1?'':'s')+'</span>' : '')+
        (r.conflicts.length ? ' · <span style="color:var(--amber);">'+r.conflicts.length+' changed by someone else since the export</span>' : '')+'</span>'+
    '</div>'+
    (metaNote ? '<div class="note">'+escapeHTML(metaNote)+'</div>' : '')+
    (!r.checkedConflicts && !fatal ? '<div class="note">This file has no export time (row 1), so changes made in the app since it was prepared cannot be detected. Export a fresh file to be safe.</div>' : '')+
    (r.errors.length ? '<div class="section-title" style="margin-top:12px;">Problems — not imported <button class="iconbtn" id="planErrCsv" style="margin-left:8px;">Download list</button></div>'+
      '<div class="tbl-scroll" style="max-height:200px;"><table class="narrow"><thead><tr><th>Row</th><th>Code</th><th>Day</th><th>Problem</th></tr></thead><tbody>'+errRows+'</tbody></table></div>' : '')+
    (r.conflicts.length ? '<div class="section-title" style="margin-top:12px;">Changed in the app after this file was exported</div>'+
      '<div class="hint">These days were changed after the file was made. They keep their current shift unless you tick the box.</div>'+
      '<div class="tbl-scroll" style="max-height:200px;"><table class="narrow"><thead><tr><th>Code</th><th>Name</th><th>Day</th><th>Now → file</th><th>Changed</th></tr></thead><tbody>'+rowsFor(r.conflicts, true)+'</tbody></table></div>'+
      '<label style="display:flex;gap:8px;align-items:center;margin-top:6px;"><input type="checkbox" id="planOverwrite"> Use the file\'s shift for these '+r.conflicts.length+' days too</label>' : '')+
    (r.changes.length ? '<div class="section-title" style="margin-top:12px;">Changes</div>'+
      '<div class="tbl-scroll" style="max-height:260px;"><table class="narrow"><thead><tr><th>Code</th><th>Name</th><th>Day</th><th>Shift</th></tr></thead><tbody>'+rowsFor(r.changes, false)+'</tbody></table></div>'+
      (r.changes.length > 300 ? '<div class="hint">Showing the first 300 of '+r.changes.length+'.</div>' : '') : '')+
    (fatal ? '<div class="note" style="margin-top:10px;">Nothing to save from '+escapeHTML(fileName)+'.</div>' :
      '<button class="btn" id="planApplyBtn" style="margin-top:14px;width:100%;">Save changes</button>');
  const errBtn = document.getElementById('planErrCsv');
  if(errBtn) errBtn.onclick = ()=>{
    const q = (v)=> '"'+String(v==null?'':v).replace(/"/g,'""')+'"';
    const csv = ['Sheet,Row,Code,Day,Problem'].concat(r.errors.map(e=>[e.sheet||'', e.line||'', e.empNo||'', e.date||'', e.message].map(q).join(','))).join('\n');
    saveBytes('Shift-plan-problems.csv', '\ufeff'+csv, 'text/csv;charset=utf-8;');
  };
  const apply = document.getElementById('planApplyBtn');
  if(apply) apply.onclick = async ()=>{
    const overwrite = document.getElementById('planOverwrite');
    const list = r.changes.concat(overwrite && overwrite.checked ? r.conflicts : []);
    if(!list.length){ alert('Nothing to save — tick the box to use the file\'s shifts for the changed days.'); return; }
    apply.disabled = true; apply.textContent = 'Saving '+list.length+' days…';
    try{
      const res = await env.applyRosterPlan(list);
      renderShiftPlanner();
      box.innerHTML = '<div class="ns-bulk-panel"><b>Saved '+res.saved+' day'+(res.saved===1?'':'s')+'.</b>'+
        (res.failed.length ? ' <span style="color:var(--rose);">'+res.failed.length+' could not be saved:</span>' : ' The Shift Planner, Shift Ledger and late counts now follow the new plan.')+'</div>'+
        (res.failed.length ? '<div class="tbl-scroll" style="max-height:200px;"><table class="narrow"><thead><tr><th>Code</th><th>Day</th><th>Reason</th></tr></thead><tbody>'+
          res.failed.slice(0, 200).map(x=>'<tr><td class="mono">'+escapeHTML(x.empNo)+'</td><td class="mono">'+fmtDate(x.date)+'</td><td>'+escapeHTML(x.message)+'</td></tr>').join('')+'</tbody></table></div>' : '');
    }catch(err){
      apply.disabled = false; apply.textContent = 'Save changes';
      alert('Could not save: '+((err && err.message) || err));
    }
  };
}

'''
rep_re(r'/\* ---- Shift Planner ---- \*/\n.*?(?=/\* ---- lightweight themed CSS visuals)', lambda m: PLANNER)

# ── 49. withdraw an approved Casual Leave / Permission (src/hrms/leaveRevoke.js): the reporting
#        manager or an administrator, only for requests dated in the running pay cycle or the one
#        before (or later); a finalized cycle is locked. A withdrawn CL puts the day's attendance
#        back as it was when the leave was approved; a withdrawn Permission stops covering
#        lateness. The database repeats the rule (migration 0022). ──
rep("Pending:'Pending', Approved:'Approved', Rejected:'Rejected'}[status] || status;",
    "Pending:'Pending', Approved:'Approved', Rejected:'Rejected', Revoked:'Approval withdrawn'}[status] || status;")
rep("""'<td>'+statusPill(l.status)+(l.decidedBy?'<div class="hint" style="margin-top:2px;">by '+l.decidedBy+' &middot; '+fmtDate(l.decidedOn)+'</div>':'')+'</td>'+""",
    """'<td>'+statusPill(l.status)+(l.decidedBy?'<div class="hint" style="margin-top:2px;">'+(l.status==='Revoked'?'approved':'by')+' by '+l.decidedBy+' &middot; '+fmtDate(l.decidedOn)+'</div>':'')+
        (l.status==='Revoked' && l.revokedBy ? '<div class="hint" style="margin-top:2px;color:var(--rose);">withdrawn by '+escapeHTML(l.revokedBy)+' &middot; '+fmtDate(l.revokedOn)+(l.revokeReason?' — '+escapeHTML(l.revokeReason):'')+'</div>' : '')+'</td>'+""")
LEAVE = r'''let leaveStatusFilter = 'All';
function cycleStartDay(){ return Number(PAYROLL_SETTINGS && PAYROLL_SETTINGS.cycleStartDay) || 25; }
function renderAdminLeave(){
  const body = document.getElementById('adminBody');
  const isManager = currentAdminAccount.role==='manager';
  const scopedLeaves = LEAVES.filter(l=> inSelectedUnit(l.empNo) && (!isManager || l.reportingManager===currentAdminAccount.username));
  const scopedIds = isManager ? new Set(STAFF.filter(s=>s.reportingManager===currentAdminAccount.username).map(s=>s.empNo)) : new Set(unitFilterStaff(STAFF).map(s=>s.empNo));
  const today = todayISO();
  const startDay = cycleStartDay();
  const windowFrom = revokeWindowStart(today, startDay);
  const filters = [['All','All'],['Pending','Pending'],['Approved','Approved'],['Rejected','Rejected'],['Revoked','Withdrawn']];
  const count = (k)=> k==='All' ? scopedLeaves.length : scopedLeaves.filter(l=>l.status===k).length;
  const shown = leaveStatusFilter==='All' ? scopedLeaves : scopedLeaves.filter(l=>l.status===leaveStatusFilter);
  const actions = (l)=>{
    if(l.status==='Pending') return '<button class="iconbtn" data-approve="'+l.id+'">Approve</button> <button class="iconbtn danger" data-reject="'+l.id+'">Reject</button>';
    if(l.status==='Approved'){
      const c = canRevoke(l, {today, startDay});
      return c.ok ? '<button class="iconbtn danger" data-revoke="'+l.id+'" title="Withdraw this approval">Withdraw approval</button>'
        : '<span class="hint" title="'+escapeAttr(c.reason)+'">Locked</span>';
    }
    return '<span class="hint">'+(l.status==='Revoked'?'Withdrawn':l.status)+'</span>';
  };
  body.innerHTML = ''+
  whosOutBoard(scopedIds)+
  '<div class="emp-toolbar"><div class="section-title" style="margin:0;">Leave &amp; permission requests</div>'+
    (isManager ? '<span class="badge teal">Routed to you as reporting manager</span>' : (adminUnitFilter!=='ALL'?'<span class="badge teal">Scoped to '+unitName(adminUnitFilter)+'</span>':''))+
  '</div>'+
  '<div class="tabs">'+filters.map(([k,label])=>'<button data-lvfilter="'+k+'" class="'+(leaveStatusFilter===k?'active':'')+'">'+label+' ('+count(k)+')</button>').join('')+'</div>'+
  '<div class="tbl-scroll"><table><thead><tr><th>ID</th><th>Staff</th><th>Type</th><th>Date</th><th>Reason</th><th>Reporting Manager</th><th>Alternative employee</th><th>Status</th><th></th></tr></thead><tbody>'+
  (shown.map(l=>leaveRow(l,{showRouting:true, showBalance:l.status==='Pending', actions})).join('') ||
    '<tr><td colspan="9" class="note">No '+(leaveStatusFilter==='All'?'':filters.find(f=>f[0]===leaveStatusFilter)[1].toLowerCase()+' ')+'requests'+(isManager?' routed to you':'')+' yet.</td></tr>')+
  '</tbody></table></div>'+
  '<div class="footnote">Approving a Casual Leave request marks that date as CL in the staff member\'s attendance, so it flows straight into Shift Ledger and Salary. Approving a Permission request doesn\'t need to touch attendance — permission-hour usage is already calculated automatically from that day\'s actual punch times. Every request names an Alternative employee from the same unit who covers the work while the staff member is away. '+
    'An approved request can be <b>withdrawn</b> while it is dated in the running or previous pay cycle (from '+fmtDate(windowFrom)+'); older requests are locked, and so is any cycle whose salary is finalized. Withdrawing a CL puts that day\'s attendance back as it was before approval and gives the CL back; a withdrawn Permission no longer covers that day\'s lateness.</div>';
  body.querySelectorAll('[data-lvfilter]').forEach(b=> b.onclick = ()=>{ leaveStatusFilter = b.dataset.lvfilter; renderAdminLeave(); });
  body.querySelectorAll('[data-approve]').forEach(btn=> btn.onclick = async ()=>{
    const l = LEAVES.find(l=>l.id===btn.dataset.approve);
    if(!l || l.status!=='Pending') return;
    btn.disabled = true;
    if(l.type==='CL'){
      // keep the day as it is now, so a later withdrawal can put it back
      let rec = (ATTENDANCE[l.empNo] || {records:[]}).records.find(r=>r.date===l.date) || null;
      let known = true;
      if(!rec && (l.date < env.cycle.start || l.date > env.cycle.end)){
        try{ rec = (await env.existingAttendance([l.empNo], l.date, l.date))[0] || null; }catch(e){ known = false; }
      }
      if(known) l.prevAttendance = snapshotDay(rec);
    }
    l.status='Approved';
    l.decidedBy = currentAdminAccount.name; l.decidedOn = todayISO();
    applyApprovedLeaveToAttendance(l);
    env.scheduleSync();
    renderAdminLeave();
  });
  body.querySelectorAll('[data-reject]').forEach(btn=> btn.onclick = ()=>{
    const l = LEAVES.find(l=>l.id===btn.dataset.reject);
    l.status='Rejected';
    l.decidedBy = currentAdminAccount.name; l.decidedOn = todayISO();
    renderAdminLeave();
  });
  body.querySelectorAll('[data-revoke]').forEach(btn=> btn.onclick = ()=> revokeLeave(LEAVES.find(l=>l.id===btn.dataset.revoke), btn));
}
async function revokeLeave(l, btn){
  if(!l) return;
  const today = todayISO();
  const c = canRevoke(l, {today, startDay: cycleStartDay()});
  if(!c.ok){ alert(c.reason); return; }
  let locked = false;
  try{ locked = await env.cycleFinalized(l.date); }catch(e){ /* the database checks again when it saves */ }
  if(locked){ alert('Salary for the pay cycle containing '+fmtDate(l.date)+' is finalized. Reopen that cycle on the Salary tab, then withdraw the approval.'); return; }
  const s = findStaff(l.empNo);
  const what = l.type==='CL' ? 'Casual Leave' : 'Permission'+(l.hours ? ' ('+l.hours+'h)' : '');
  const effect = l.type==='CL' ? 'That day goes back to its attendance before the leave was approved, and the CL is given back.'
    : 'The permission will no longer cover lateness on that day.';
  const reason = prompt('Withdraw the approved '+what+' for '+(s ? s.name : l.empNo)+' on '+fmtDate(l.date)+'?\n\n'+effect+'\n\nReason (shown to the staff member):', '');
  if(reason===null) return;
  if(btn) btn.disabled = true;
  let note = '';
  if(l.type==='CL'){
    let current = (ATTENDANCE[l.empNo] || {records:[]}).records.find(r=>r.date===l.date) || null;
    try{
      if(!current && (l.date < env.cycle.start || l.date > env.cycle.end)) current = (await env.existingAttendance([l.empNo], l.date, l.date))[0] || null;
      const plan = attendanceAfterRevoke(current, l.prevAttendance);
      if(plan.action==='set') await env.setAttendanceDay(l.empNo, l.date, plan.rec);
      else if(plan.action==='delete') await env.setAttendanceDay(l.empNo, l.date, null);
      note = plan.note;
    }catch(err){
      if(btn) btn.disabled = false;
      alert('Could not update that day\'s attendance, so the approval was not withdrawn: '+((err && err.message) || err));
      return;
    }
  }
  l.status = 'Revoked';
  l.revokedBy = currentAdminAccount.name; l.revokedOn = today; l.revokeReason = reason.trim();
  env.scheduleSync();
  renderAdminLeave();
  alert('Approval withdrawn.'+(note ? ' '+note : ''));
}
'''
rep_re(r'function renderAdminLeave\(\)\{\n.*?(?=function applyApprovedLeaveToAttendance\(l\)\{)', lambda m: LEAVE)

# ── 50. staff who punch at more than one unit (src/hrms/multiUnit.js): a Multi-unit column in
#        Staff Master; every attendance import is logged with the unit its file belongs to and the
#        dates it covered; afterwards (and from Shift Ledger → Multi-unit check) the multi-unit
#        staff with a single punch or an absence are listed with the units' files still missing. ──
rep("""<th title="Weekly off day — when set, it replaces the Sat/Sun weekly offs from the biometric device for this person">Weekly off</th><th>Net salary</th>""",
    """<th title="Weekly off day — when set, it replaces the Sat/Sun weekly offs from the biometric device for this person">Weekly off</th><th title="Punches at more than one unit — the attendance import checks these staff for days that still need a file from the other unit">Multi-unit</th><th>Net salary</th>""")
rep("""      '</select></td>'+
      '<td><input class="editable mono" data-field="netSalary" value="'+e.netSalary+'" inputmode="numeric"></td>'+""",
    """      '</select></td>'+
      '<td><select class="editable" data-field="multiUnit" title="Punches at more than one unit">'+
        '<option value="false"'+(e.multiUnit?'':' selected')+'>No</option><option value="true"'+(e.multiUnit?' selected':'')+'>Yes</option>'+
      '</select></td>'+
      '<td><input class="editable mono" data-field="netSalary" value="'+e.netSalary+'" inputmode="numeric"></td>'+""")
rep("""      const numericFields = ['netSalary','monthlyCL','monthlyPermissionHours'];""",
    """      if(field==='multiUnit'){ s.multiUnit = inp.value==='true'; return; }
      const numericFields = ['netSalary','monthlyCL','monthlyPermissionHours'];""")
# Shift Ledger: Multi-unit check button
rep("""  '<div class="emp-toolbar"><div></div><button class="btn" id="attImportBtn">+ Import attendance</button></div>'+""",
    """  '<div class="emp-toolbar"><div></div><div style="display:flex;gap:8px;"><button class="iconbtn" id="multiUnitBtn" title="Staff who punch at more than one unit: days with a single punch or an absence that may need the other unit\\'s file">Multi-unit check</button><button class="btn" id="attImportBtn">+ Import attendance</button></div></div>'+""")
rep("""  document.getElementById('attImportBtn').onclick = ()=>{""",
    """  document.getElementById('multiUnitBtn').onclick = ()=>{
    const today = todayISO();
    openMultiUnitCheck(env.cycle.start, env.cycle.end < today ? env.cycle.end : today);
  };
  document.getElementById('attImportBtn').onclick = ()=>{""")
# after an import: log it, check multi-unit staff, show the result
rep("""  document.getElementById('modalRoot').innerHTML = '';
  alert('Import complete: '+added+' new record(s) added, '+updated+' existing record(s) updated.');
  renderAdminLedger();
  env.afterImport();""", """  document.getElementById('modalRoot').innerHTML = '';
  const dates = records.map(r=>r.date).sort();
  const from = dates[0], to = dates[dates.length-1];
  const fu = fileUnit(records.map(r=>r.empNo), new Map(STAFF.map(s=>[s.empNo, s])));
  // worked out before the reload below, while every imported day (in or outside the cycle) is in memory
  const gaps = multiUnitGaps(STAFF, ATTENDANCE, from, to);
  renderAdminLedger();
  try{
    await env.logImport({unit: fu.unit, from, to, staff: new Set(records.map(r=>r.empNo)).size, records: records.length, by: currentAdminAccount ? currentAdminAccount.name : ''});
  }catch(e){ /* the attendance is saved either way; only this file's coverage note is lost */ }
  await env.afterImport();
  openMultiUnitCheck(from, to, {added, updated, unit: fu.unit}, gaps);""")
MU = r'''
/* ---- staff who punch at more than one unit ---- */
async function openMultiUnitCheck(from, to, info, gaps){
  const multi = STAFF.filter(s=>s.multiUnit);
  const list = gaps || multiUnitGaps(STAFF, ATTENDANCE, from, to);
  let log = null;
  try{ log = await env.importLog(from, to); }catch(e){ log = null; }
  const units = UNITS.filter(u=>!u.suspended).map(u=>u.code);
  const cov = log ? coverage(log, units, from, to) : null;
  const span = (a, b)=> a===b ? fmtDate(a) : fmtDate(a)+' – '+fmtDate(b);
  const dayList = (ds)=> ds.length ? ranges(ds).map(r=>span(r.from, r.to)).join(', ') : '—';
  const missingAny = cov && cov.some(c=>c.missing.length);
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal">'+
    '<div class="modal-head"><h3 style="font-size:15px;">'+(info ? 'Import complete' : 'Multi-unit check')+' — '+escapeHTML(span(from, to))+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      (info ? '<div class="ns-bulk-panel"><b>'+info.added+' new and '+info.updated+' updated attendance records saved.</b> '+
        '<span class="hint" style="margin:0;">This file looks like '+(info.unit ? '<b>'+escapeHTML(unitName(info.unit))+'</b>\'s device' : 'a mix of units')+'.</span></div>' : '')+
      '<div class="section-title" style="margin-top:12px;">Unit files imported for these dates</div>'+
      (cov ? '<ul style="margin:4px 0 0 18px;padding:0;">'+cov.map(c=>'<li>'+escapeHTML(unitName(c.unit))+': '+
          (c.missing.length ? '<span style="color:var(--rose);">not imported for '+c.missing.map(m=>span(m.from, m.to)).join(', ')+'</span>' : '<span style="color:var(--teal);">imported for every day</span>')+'</li>').join('')+'</ul>'+
          '<div class="hint">Imports are recorded from now on; files imported before this check was added are not listed.</div>'
        : '<div class="note">Could not read the import record.</div>')+
      '<div class="section-title" style="margin-top:14px;">Multi-unit staff to check'+(multi.length ? ' ('+multi.length+' marked in Staff Master)' : '')+'</div>'+
      (!multi.length ? '<div class="note">No staff are marked <b>Multi-unit</b> yet — set it in Staff Master for everyone who punches at more than one unit.</div>' :
       !list.length ? '<div class="note" style="color:var(--teal);">Every day has an IN and an OUT for the multi-unit staff — nothing to check.</div>' :
        '<div class="hint">A single punch or an absence for these staff usually means another unit\'s file for that day has not been imported yet'+(missingAny ? ' (see above)' : '')+'. If every unit\'s file is in, it is a real missed punch or absence.</div>'+
        '<div class="tbl-scroll" style="max-height:320px;"><table class="narrow"><thead><tr><th>Code</th><th>Name</th><th>Home unit</th><th>Single punch</th><th>Absent</th></tr></thead><tbody>'+
          list.map(g=>{ const s = findStaff(g.empNo) || {};
            return '<tr><td class="mono">'+escapeHTML(g.empNo)+'</td><td>'+escapeHTML(g.name)+'</td><td>'+escapeHTML(unitName(s.unitCode)||'—')+'</td>'+
              '<td class="mono">'+dayList(g.single)+'</td><td class="mono">'+dayList(g.absent)+'</td></tr>'; }).join('')+
        '</tbody></table></div>')+
    '</div>'+
  '</div></div>';
  const close = ()=>{ modalRoot.innerHTML=''; };
  document.getElementById('modalClose').onclick = close;
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
}
'''
rep("""/* ---- Shift Planner ---- */""", MU.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 51. "Present days" on a staff member's page counts against every calendar day of the pay cycle
#        (26 Oct – 25 Nov = 31), not the cycle minus weekly offs and holidays. ──
rep("""    stat('Present days', summary.presentDays+' / '+ (summary.cycleLen-summary.woDays-summary.holidayDays))+""",
    """    stat('Present days', summary.presentDays+' / '+ env.cycle.dates.length)+""")

# ── 52. top administrator (Payroll Settings → "Top administrator"): every Manager without a reporting
#        manager — now or added later — reports to this person; shown on their page and in the leave
#        list, and they no longer count as "no reporting manager". Requests still go to administrators. ──
rep("""  '<div class="hint">When off, staff see only their attendance, tasks and leave.</div>'+""",
    """  '<div class="hint">When off, staff see only their attendance, tasks and leave.</div>'+
  '<div class="section-title">Top administrator</div>'+
  '<div class="form-row" style="max-width:360px;"><label>Name</label><input id="psTopMgr" value="'+escapeAttr(p.topReportingManager||'')+'" placeholder="e.g. Arulmani Ayyamperumal"></div>'+
  '<div class="hint">Every Manager without a reporting manager reports to this administrator — now and when new managers are added. Their requests are approved by administrators.</div>'+""")
rep("""    p.staffSalaryVisible = document.getElementById('psStaffSal').checked;""",
    """    p.staffSalaryVisible = document.getElementById('psStaffSal').checked;
    p.topReportingManager = document.getElementById('psTopMgr').value.trim();""")
rep("""function staffSalaryHidden(){ return !PAYROLL_SETTINGS.staffSalaryVisible; }""",
    """function staffSalaryHidden(){ return !PAYROLL_SETTINGS.staffSalaryVisible; }
/* a Manager with no reporting manager reports to the top administrator (Payroll Settings) */
function topManagerFor(emp){
  const top = (PAYROLL_SETTINGS && PAYROLL_SETTINGS.topReportingManager) || '';
  return top && emp && emp.role==='Manager' && (!emp.reportingManager || !findStaff(emp.reportingManager)) ? top : '';
}""")
rep("""(findStaff(emp.reportingManager)?findStaff(emp.reportingManager).name:'Not assigned — Administrator approves your requests')""",
    """(findStaff(emp.reportingManager)?findStaff(emp.reportingManager).name:(topManagerFor(emp) ? escapeHTML(topManagerFor(emp))+' (Administrator)' : 'Not assigned — Administrator approves your requests'))""")
rep("""(opts.showRouting ? '<td>'+(mgr?mgr.name:'—')+'</td>""",
    """(opts.showRouting ? '<td>'+(mgr?mgr.name:(s && topManagerFor(s) ? escapeHTML(topManagerFor(s))+' (Administrator)' : '—'))+'</td>""")
rep("""  const noManager = scopedStaff.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)).length;""",
    """  const noManager = scopedStaff.filter(s=>(!s.reportingManager || !findStaff(s.reportingManager)) && !topManagerFor(s)).length;""")
rep("""xl(()=>xStaffTree('No reporting manager', scopedStaff.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)),""",
    """xl(()=>xStaffTree('No reporting manager', scopedStaff.filter(s=>(!s.reportingManager || !findStaff(s.reportingManager)) && !topManagerFor(s)),""")

# ── 53. shifts that start at the same time (Morning Shift 1 / 2 / DMO's Shift 1 at 08:00, …): the staff
#        member's own Staff Master shift wins the tie, so their own shift name is shown. ──
rep("""  if(!pool.length) return own || nearestShift(inMin);
  let best=pool[0], bd=Infinity;
  for(const s of pool){ const d=Math.abs(inMin-shiftStartMin(s)); if(d<bd){ bd=d; best=s; } }""",
    """  if(!pool.length) return own || nearestShift(inMin);
  let best=pool[0], bd=Infinity;
  for(const s of pool){ const d=Math.abs(inMin-shiftStartMin(s)); if(d<bd || (d===bd && own && s.code===own.code)){ bd=d; best=s; } }""")

# ── 54. notification bell (administrators): tasks sent to the signed-in admin account (hr_notifications,
#        migration 0026) — each with steps to follow, the staff it concerns and a button to the screen. ──
rep("""    '<button class="iconbtn" id="adminChangePwBtn">Change password</button>'+""",
    """    (role==='admin' ? '<button class="iconbtn notif-bell" id="adminBellBtn" title="Notifications">&#128276;<span class="notif-count" id="adminBellCount" hidden></span></button>' : '')+
    '<button class="iconbtn" id="adminChangePwBtn">Change password</button>'+""")
rep("""  document.getElementById('adminChangePwBtn').onclick = ()=> openChangePasswordModal('admin');""",
    """  document.getElementById('adminChangePwBtn').onclick = ()=> openChangePasswordModal('admin');
  const bellBtn = document.getElementById('adminBellBtn');
  if(bellBtn){ bellBtn.onclick = ()=> openNotifications(); paintBell(); if(!NOTIFS_LOADED) loadNotifs(); }""")
NB = """
/* ---- Notifications (the bell in the admin header) ---- */
let NOTIFS = [], NOTIFS_LOADED = false, NOTIFS_FILTER = 'open';
const NOTIF_SCREENS = {overview:'Overview', staff:'Staff Master', masters:'Masters', shiftmaster:'Shift Master', ledger:'Shift Ledger', planner:'Shift Planner', tasks:'Tasks', leave:'Leave & Permission', salary:'Salary', reports:'Reports'};
async function loadNotifs(){
  NOTIFS_LOADED = true;
  try{ NOTIFS = await env.notifications(); }catch(e){ NOTIFS = []; }
  paintBell();
}
function paintBell(){
  const el = document.getElementById('adminBellCount');
  const btn = document.getElementById('adminBellBtn');
  if(!el || !btn) return;
  const open = NOTIFS.filter(n=>!n.doneAt).length;
  const unread = NOTIFS.filter(n=>!n.doneAt && !n.readAt).length;
  el.hidden = !open;
  el.textContent = open;
  btn.classList.toggle('notif-unread', unread>0);
  btn.title = open ? open+' open notification'+(open>1?'s':'')+(unread ? ' ('+unread+' new)' : '') : 'Notifications';
}
function notifCard(n){
  const screen = NOTIF_SCREENS[n.screen];
  return '<div class="notif-card'+(n.doneAt?' notif-done':'')+(!n.readAt?' notif-new':'')+'">'+
    '<div class="notif-head"><b>'+escapeHTML(n.title)+'</b>'+
      (n.doneAt ? '<span class="badge teal">Done</span>' : (!n.readAt ? '<span class="badge amber">New</span>' : '<span class="badge slate">Open</span>'))+'</div>'+
    '<div class="hint" style="margin:2px 0 6px;">'+escapeHTML(new Date(n.createdAt).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}))+
      (n.createdBy ? ' &middot; from '+escapeHTML(n.createdBy) : '')+
      (n.doneAt ? ' &middot; done '+escapeHTML(fmtDate(String(n.doneAt).slice(0,10)))+(n.doneBy ? ' by '+escapeHTML(n.doneBy) : '') : '')+'</div>'+
    (n.message ? '<div style="margin-bottom:6px;">'+escapeHTML(n.message)+'</div>' : '')+
    (n.items && n.items.length ? '<div class="tbl-scroll" style="max-height:220px;margin-bottom:6px;"><table class="narrow"><thead><tr><th>Code</th><th>Name</th><th>What to check</th></tr></thead><tbody>'+
      n.items.map(it=>'<tr><td class="mono">'+escapeHTML(it.code||'')+'</td><td>'+escapeHTML(it.name||'')+'</td><td>'+escapeHTML(it.detail||'')+'</td></tr>').join('')+'</tbody></table></div>' : '')+
    (n.steps && n.steps.length ? '<div class="section-title" style="margin:6px 0 2px;">How to fix</div><ol class="notif-steps">'+n.steps.map(st=>'<li>'+escapeHTML(st)+'</li>').join('')+'</ol>' : '')+
    '<div class="notif-actions">'+
      (screen ? '<button class="btn" data-notif-open="'+n.id+'">Open '+escapeHTML(screen)+'</button>' : '')+
      (n.doneAt ? '<button class="iconbtn" data-notif-reopen="'+n.id+'">Not done yet</button>' : '<button class="iconbtn" data-notif-done="'+n.id+'">Mark as done</button>')+
    '</div>'+
  '</div>';
}
async function openNotifications(){
  if(!NOTIFS_LOADED) await loadNotifs();
  const fresh = NOTIFS.filter(n=>!n.readAt && !n.doneAt);
  const modalRoot = document.getElementById('modalRoot');
  const draw = ()=>{
    const list = NOTIFS.filter(n=> NOTIFS_FILTER==='open' ? !n.doneAt : NOTIFS_FILTER==='done' ? !!n.doneAt : true);
    const openCount = NOTIFS.filter(n=>!n.doneAt).length;
    modalRoot.innerHTML = ''+
    '<div class="modal-back" id="modalBack"><div class="modal" style="max-width:760px;">'+
      '<div class="modal-head"><h3 style="font-size:15px;">Notifications</h3><button class="closebtn" id="modalClose">&#10005;</button></div>'+
      '<div class="modal-body">'+
        '<div class="tabs" style="margin-bottom:10px;">'+
          [['open','Open ('+openCount+')'],['done','Done'],['all','All']].map(t=>'<button data-notif-filter="'+t[0]+'" class="'+(NOTIFS_FILTER===t[0]?'active':'')+'">'+t[1]+'</button>').join('')+
        '</div>'+
        (list.length ? list.map(notifCard).join('') : '<div class="note">'+(NOTIFS_FILTER==='open' ? 'Nothing to do — every notification is done.' : 'No notifications here.')+'</div>')+
      '</div>'+
    '</div></div>';
    const close = ()=>{ modalRoot.innerHTML=''; };
    document.getElementById('modalClose').onclick = close;
    document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
    modalRoot.querySelectorAll('[data-notif-filter]').forEach(b=> b.onclick = ()=>{ NOTIFS_FILTER = b.dataset.notifFilter; draw(); });
    modalRoot.querySelectorAll('[data-notif-open]').forEach(b=> b.onclick = ()=>{
      const n = NOTIFS.find(x=>String(x.id)===b.dataset.notifOpen);
      close();
      if(n && n.screen){ adminTab = n.screen; renderAdmin(); }
    });
    const mark = async (id, done)=>{
      const n = NOTIFS.find(x=>String(x.id)===String(id));
      if(!n) return;
      try{
        await env.updateNotification(n.id, {done, by: currentAdminAccount ? currentAdminAccount.name : ''});
        n.doneAt = done ? new Date().toISOString() : null;
        n.doneBy = done ? (currentAdminAccount ? currentAdminAccount.name : '') : '';
      }catch(e){ alert('Could not save: '+(e && e.message ? e.message : e)); }
      paintBell(); draw();
    };
    modalRoot.querySelectorAll('[data-notif-done]').forEach(b=> b.onclick = ()=> mark(b.dataset.notifDone, true));
    modalRoot.querySelectorAll('[data-notif-reopen]').forEach(b=> b.onclick = ()=> mark(b.dataset.notifReopen, false));
  };
  draw();
  for(const n of fresh){
    try{ await env.updateNotification(n.id, {read: true}); n.readAt = new Date().toISOString(); }catch(e){}
  }
  paintBell();
}
"""
rep("""/* ---- Shift Planner ---- */""", NB.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 55. staff can report directly to the top administrator (Payroll Settings → "Top administrator", who has
#        no staff code): reporting_manager '@top'. Offered in every reporting-manager list; their requests
#        go to administrators. Overview gets a "Reporting managers" list with each one's direct reports. ──
rep("""  return top && emp && emp.role==='Manager' && (!emp.reportingManager || !findStaff(emp.reportingManager)) ? top : '';""",
    """  if(emp && emp.reportingManager===TOP_MGR) return top || 'Top administrator';
  return top && emp && emp.role==='Manager' && (!emp.reportingManager || !findStaff(emp.reportingManager)) ? top : '';""")
rep("""/* a Manager with no reporting manager reports to the top administrator (Payroll Settings) */""",
    """/* staff whose reporting manager is the top administrator (no staff code) */
const TOP_MGR = '@top';
function topMgrLabel(){ return ((PAYROLL_SETTINGS && PAYROLL_SETTINGS.topReportingManager) || 'Top administrator')+' (Administrator)'; }
function topMgrOption(cur){ return '<option value="'+TOP_MGR+'"'+(cur===TOP_MGR?' selected':'')+'>'+escapeHTML(topMgrLabel())+'</option>'; }
function hasManager(s){ return !!s && (s.reportingManager===TOP_MGR || (!!s.reportingManager && !!findStaff(s.reportingManager))); }
/* a Manager with no reporting manager reports to the top administrator (Payroll Settings) */""")
# Staff Master row, bulk bar, new-staff sheet, Add staff dialog
rep("""STAFF.filter(m=>m.role==='Manager' && m.empNo!==e.empNo).map(m=>'<option value="'+m.empNo+'" '+(e.reportingManager===m.empNo?'selected':'')""",
    """topMgrOption(e.reportingManager)+STAFF.filter(m=>m.role==='Manager' && m.empNo!==e.empNo).map(m=>'<option value="'+m.empNo+'" '+(e.reportingManager===m.empNo?'selected':'')""")
rep("""managers.map(m=>'<option value="'+m.empNo+'">'+m.name+' ('+m.empNo+')</option>').join('')+""",
    """topMgrOption('')+managers.map(m=>'<option value="'+m.empNo+'">'+m.name+' ('+m.empNo+')</option>').join('')+""")
rep("""const who = v ? (findStaff(v)||{}).name : 'none';""",
    """const who = v===TOP_MGR ? topMgrLabel() : v ? (findStaff(v)||{}).name : 'none';""")
rep("""const mgrOpts = '<option value="">— none —</option>'+STAFF.filter""",
    """const mgrOpts = '<option value="">— none —</option>'+topMgrOption('')+STAFF.filter""")
rep("""STAFF.filter(m=>m.role==='Manager').map(m=>'<option value="'+m.empNo+'">'+m.name+'</option>').join('')+""",
    """topMgrOption('')+STAFF.filter(m=>m.role==='Manager').map(m=>'<option value="'+m.empNo+'">'+m.name+'</option>').join('')+""")
# Overview → assign reporting managers
rep("""managers().filter(m=>m.empNo!==selfEmp)""", """topMgrOption(cur)+managers().filter(m=>m.empNo!==selfEmp)""")
rep("""const left = sorted.filter(s=>!s.reportingManager || !findStaff(s.reportingManager)).length;""",
    """const left = sorted.filter(s=>!hasManager(s)).length;""")
rep("""const ok = s.reportingManager && findStaff(s.reportingManager);""", """const ok = hasManager(s);""")
rep("""savedMsg = n ? (m ? n+' set to '+m.name""", """savedMsg = n ? (mgr===TOP_MGR ? n+' set to '+topMgrLabel() : m ? n+' set to '+m.name""")
# staff page in the explorer
rep(""": '<span class="badge rose">No reporting manager</span>')""",
    """: (topManagerFor(s) ? '<span class="badge slate">Reporting manager: '+escapeHTML(topManagerFor(s))+' (Administrator)</span>' : '<span class="badge rose">No reporting manager</span>'))""")
# Staff master report
rep("""+(m?m.name:'—')+'</td><td>'+s.shiftCode""", """+(m?m.name:(topManagerFor(s)||'—'))+'</td><td>'+s.shiftCode""")
rep("""unitName(s.unitCode),m?m.name:'',s.shiftCode""", """unitName(s.unitCode),m?m.name:topManagerFor(s),s.shiftCode""")
# Overview: the reporting managers list
rep("""stat('Staff with no Reporting Manager', noManager,""",
    """stat('Reporting managers', xManagerRows(scopedStaff).length, '', xl(()=>xManagers('Reporting managers', scopedStaff)))+
        stat('Staff with no Reporting Manager', noManager,""")
rep("""function xStaffList(title, list, hint, opts){""",
    """/* every reporting manager (the top administrator first) with their direct reports among `list` */
function xManagerRows(list){
  const out = [];
  const top = (PAYROLL_SETTINGS && PAYROLL_SETTINGS.topReportingManager) || '';
  const topReports = list.filter(s=>s.reportingManager===TOP_MGR || (!!top && !!topManagerFor(s)));
  if(top || topReports.length) out.push({name: top || 'Top administrator', code: '', admin: true, reports: topReports});
  STAFF.filter(m=>m.role==='Manager' && m.active!==false).sort((a,b)=>a.name.localeCompare(b.name))
    .forEach(m=> out.push({name: m.name, code: m.empNo, admin: false, reports: list.filter(s=>s.reportingManager===m.empNo)}));
  return out;
}
function xManagers(title, list){
  return {title, build: ()=>{
    const rows = xManagerRows(list).map(r=> xRow(r.reports.length ? xl(()=>xStaffList('Reports of '+r.name, r.reports)) : '', [
      r.code ? xMono(r.code) : '<span class="hint" style="margin:0;">no staff code</span>',
      escapeHTML(r.name)+(r.admin ? ' <span class="badge slate">Administrator</span>' : ''),
      r.code ? escapeHTML(deptName((findStaff(r.code)||{}).department)||'—') : '—',
      xMono(r.reports.length)]));
    return xHint('Each reporting manager and the staff who report directly to them. Click a row to see the staff. Staff reporting to the administrator send their leave and permission requests to the administrators.')+
      xTable(['Code','Reporting manager','Department','Direct reports'], rows, 'No reporting managers yet.');
  }};
}
function xStaffList(title, list, hint, opts){""")

# ── 56. approved leave set by the reporting manager (type / attendance status 'AL', migration 0027,
#        absencesForLeave in leaveRevoke.js): an absence in the running or previous pay cycle becomes a
#        paid leave day that does not use CL. Created from Leave & Permission; withdrawn like any approval. ──
rep("""} else if(rec.status==='CL'){""", """} else if(rec.status==='AL'){
        row.note='Approved leave (set by reporting manager) - paid, CL not used';
      } else if(rec.status==='CL'){""")
rep("""clDays:0, absentDays:0""", """clDays:0, alDays:0, absentDays:0""")
rep("""clDays: rows.filter(r=>r.status==='CL').length,""", """clDays: rows.filter(r=>r.status==='CL').length,
    alDays: rows.filter(r=>r.status==='AL').length,""")
rep("""{P:'Present', CL:'CL', A:'Absent',""", """{P:'Present', CL:'CL', AL:'Approved leave', A:'Absent',""")
rep("""({WO:'WO',A:'A',CL:'CL'})""", """({WO:'WO',A:'A',CL:'CL',AL:'AL'})""")
rep("""const order = {P:0, CL:1, A:2, WO:3, H:4};""", """const order = {P:0, CL:1, AL:1, A:2, WO:3, H:4};""")
rep("""stat('Casual leave', count('CL'))""", """stat('Leave (CL / approved)', count('CL')+count('AL'))""")
n = script.count("+l.type+")
script = script.replace("+l.type+", "+leaveTypeLabel(l.type)+")
assert n >= 3, n
rep("""escapeHTML(l.type)+(l.hours""", """escapeHTML(leaveTypeLabel(l.type))+(l.hours""")
rep("""if(l.type!=='CL') return;""", """if(l.type!=='CL' && l.type!==APPROVED_LEAVE) return;""")
rep("""if(rec){ rec.status='CL'; delete rec.in; delete rec.out; }""", """if(rec){ rec.status=l.type; delete rec.in; delete rec.out; }""")
rep("""else { att.records.push({date:l.date, status:'CL'});""", """else { att.records.push({date:l.date, status:l.type});""")
rep("""const what = l.type==='CL' ? 'Casual Leave' :""", """const what = l.type===MANAGER_WO ? 'Week off' : l.type===APPROVED_LEAVE ? 'Approved leave' : l.type==='CL' ? 'Casual Leave' :""")
rep("""const effect = l.type==='CL' ?""", """const effect = l.type===MANAGER_WO ? 'The week off set for that day is removed, so the day counts as before (Absent, unless it is their usual weekly off).' : l.type===APPROVED_LEAVE ? 'That day goes back to how it was before the leave was set (Absent), so CL or loss of pay applies again.' : l.type==='CL' ?""")
rep_re(r"let note = '';(\s*)if\(l\.type==='CL'\)\{", r"let note = '';\1if(l.type==='CL' || l.type===APPROVED_LEAVE){")
rep("""attendanceAfterRevoke(current, l.prevAttendance)""", """attendanceAfterRevoke(current, l.prevAttendance, l.type)""")
rep("""'<div class="emp-toolbar"><div class="section-title" style="margin:0;">Leave &amp; permission requests</div>'+""",
    """'<div class="emp-toolbar"><div class="section-title" style="margin:0;">Leave &amp; permission requests</div>'+
    '<button class="btn sm" id="alAddBtn" title="Turn an absence of your staff into approved leave (paid, does not use CL) or a week off">+ Approved leave / week off for an absence</button>'+""")
rep("""body.querySelectorAll('[data-revoke]').forEach(btn=> btn.onclick = ()=> revokeLeave(LEAVES.find(l=>l.id===btn.dataset.revoke), btn));""",
    """body.querySelectorAll('[data-revoke]').forEach(btn=> btn.onclick = ()=> revokeLeave(LEAVES.find(l=>l.id===btn.dataset.revoke), btn));
  document.getElementById('alAddBtn').onclick = ()=> openApprovedLeaveDialog(scopedIds);""")
AL = """
/* ---- Approved leave for an absence (reporting manager / administrator) ---- */
const APPROVED_LEAVE = 'AL';
const MANAGER_WO = 'WO';
function leaveTypeLabel(t){ return t===APPROVED_LEAVE ? 'Approved leave' : t===MANAGER_WO ? 'Week off' : t; }
function openApprovedLeaveDialog(scopedIds){
  const isMgr = currentAdminAccount.role==='manager';
  const today = todayISO();
  const startDay = cycleStartDay();
  const windowFrom = revokeWindowStart(today, startDay);
  const finalized = !!(env.data.PAYROLL && env.data.PAYROLL.run);
  const staff = STAFF.filter(s=>scopedIds.has(s.empNo) && s.active!==false && (!isMgr || s.reportingManager===currentAdminAccount.username))
    .sort((a,b)=>a.name.localeCompare(b.name));
  const items = [];
  staff.forEach(s=>{
    const att = ATTENDANCE[s.empNo];
    if(!att) return;
    const recs = normalizePunches(att.records, {weeklyOff: s.weeklyOff, weeklyOffHistory: s.weeklyOffHistory, plan: planFor(ROSTER, s.empNo)});
    absencesForLeave(recs, LEAVES.filter(l=>l.empNo===s.empNo), {today, startDay})
      .forEach(a=> items.push({s, date: a.date, pending: a.pending}));
  });
  let who = '';
  let markAs = APPROVED_LEAVE;
  const modalRoot = document.getElementById('modalRoot');
  const blocked = finalized ? 'Salary for this pay cycle is finalized. Reopen it on the Salary tab first.'
    : env.cycle.end < windowFrom ? 'Approved leave can only be set in the running pay cycle or the previous one (from '+fmtDate(windowFrom)+'). Choose a newer pay cycle at the top.' : '';
  const draw = ()=>{
    const shown = items.filter(x=> !who || x.s.empNo===who);
    modalRoot.innerHTML = ''+
    '<div class="modal-back" id="modalBack"><div class="modal" style="max-width:720px;">'+
      '<div class="modal-head"><h3 style="font-size:15px;">Approved leave or week off for an absence</h3><button class="closebtn" id="modalClose">&#10005;</button></div>'+
      '<div class="modal-body">'+
        '<div class="hint" style="margin-bottom:8px;">Tick the absences to change. <b>Approved leave</b>: the day is paid and does not use their CL. <b>Week off</b>: the day becomes a weekly off (set in the Shift Planner for that day). '+
          'Only days in the running or previous pay cycle (from '+fmtDate(windowFrom)+') up to today. You can withdraw it later from the Approved list. '+
          'This shows the pay cycle selected at the top: '+escapeHTML(env.cycle.label || (fmtDate(env.cycle.start)+' – '+fmtDate(env.cycle.end)))+'.</div>'+
        (blocked ? '<div class="note">'+blocked+'</div>' :
        (!items.length ? '<div class="note">No absences to mark'+(isMgr ? ' for your staff' : '')+' in this pay cycle.</div>' :
          '<div class="form-grid"><div class="form-row"><label>Mark as</label><select id="alMark">'+
            '<option value="'+APPROVED_LEAVE+'"'+(markAs===APPROVED_LEAVE?' selected':'')+'>Approved leave (paid, no CL used)</option>'+
            '<option value="'+MANAGER_WO+'"'+(markAs===MANAGER_WO?' selected':'')+'>Week off</option></select></div>'+
          '<div class="form-row"><label>Staff</label><select id="alWho"><option value="">All staff with absences ('+new Set(items.map(x=>x.s.empNo)).size+')</option>'+
            [...new Map(items.map(x=>[x.s.empNo, x.s])).values()].map(s=>'<option value="'+escapeAttr(s.empNo)+'"'+(who===s.empNo?' selected':'')+'>'+escapeHTML(s.name)+' ('+escapeHTML(s.empNo)+')</option>').join('')+'</select></div></div>'+
          '<div class="tbl-scroll" style="max-height:300px;"><table class="narrow"><thead><tr><th><input type="checkbox" id="alAll" title="Tick all shown"></th><th>Code</th><th>Name</th><th>Date</th><th></th></tr></thead><tbody>'+
            shown.map((x)=>{ const i = items.indexOf(x);
              return '<tr><td>'+(x.pending ? '' : '<input type="checkbox" class="al-pick" data-i="'+i+'">')+'</td><td class="mono">'+escapeHTML(x.s.empNo)+'</td><td>'+escapeHTML(x.s.name)+'</td>'+
                '<td class="mono">'+fmtDate(x.date)+' '+dayName(x.date)+'</td><td>'+(x.pending ? '<span class="hint" style="margin:0;">A leave request is pending for this day: approve it in the list</span>' : '')+'</td></tr>'; }).join('')+
          '</tbody></table></div>'+
          '<div class="form-row" style="margin-top:10px;"><label>Reason (shown to the staff member)</label><textarea id="alReason" rows="2" placeholder="e.g. informed the manager in advance"></textarea></div>'+
          '<div class="error-text" id="alError"></div>'+
          '<button class="btn" id="alSave" style="width:100%;">Mark ticked days as '+(markAs===MANAGER_WO ? 'week off' : 'approved leave')+'</button>'))+
      '</div>'+
    '</div></div>';
    const close = ()=>{ modalRoot.innerHTML=''; };
    document.getElementById('modalClose').onclick = close;
    document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
    const whoSel = document.getElementById('alWho');
    if(whoSel) whoSel.onchange = ()=>{ who = whoSel.value; draw(); };
    const markSel = document.getElementById('alMark');
    if(markSel) markSel.onchange = ()=>{ markAs = markSel.value; draw(); };
    const all = document.getElementById('alAll');
    if(all) all.onchange = ()=> modalRoot.querySelectorAll('.al-pick').forEach(c=> c.checked = all.checked);
    const save = document.getElementById('alSave');
    if(!save) return;
    save.onclick = async ()=>{
      const picked = [...modalRoot.querySelectorAll('.al-pick')].filter(c=>c.checked).map(c=>items[Number(c.dataset.i)]);
      const reason = document.getElementById('alReason').value.trim();
      const err = document.getElementById('alError');
      if(!picked.length){ err.textContent = 'Tick at least one absence.'; return; }
      if(!reason){ err.textContent = 'Please give a reason.'; return; }
      const newLeave = (x, type, prev)=> ({id: env.tempId('L'), empNo: x.s.empNo, type, appliedOn: today, date: x.date,
          reason, status: 'Approved', reportingManager: isMgr ? currentAdminAccount.username : (x.s.reportingManager || ''), altEmpNo: '',
          decidedBy: currentAdminAccount.name, decidedOn: today, prevAttendance: prev});
      if(markAs===MANAGER_WO){
        // the week off is a planned WO for that day in the Shift Planner, which attendance reads as a weekly off
        save.disabled = true; save.textContent = 'Saving…';
        const before = new Map(picked.map(x=>[x.s.empNo+'|'+x.date, ROSTER[rosterKey(x.s.empNo, x.date)] || null]));
        let res;
        try{ res = await env.applyRosterPlan(picked.map(x=>({empNo: x.s.empNo, date: x.date, to: PLAN_OFF}))); }
        catch(e){ save.disabled = false; save.textContent = 'Mark ticked days as week off'; err.textContent = 'Could not save: '+((e && e.message) || e); return; }
        const failed = new Set(res.failed.map(f=>f.empNo+'|'+f.date));
        const ok = picked.filter(x=>!failed.has(x.s.empNo+'|'+x.date));
        ok.forEach(x=> LEAVES.push(newLeave(x, MANAGER_WO, {roster: before.get(x.s.empNo+'|'+x.date)})));
        if(ok.length) env.scheduleSync();
        close();
        renderAdminLeave();
        alert(ok.length+' absence'+(ok.length===1?'':'s')+' marked as week off.'+(res.failed.length ? ' Not saved ('+res.failed.length+'): '+res.failed.map(f=>f.empNo+' '+fmtDate(f.date)+' - '+f.message).join('; ') : ''));
        return;
      }
      picked.forEach(x=>{
        const raw = (ATTENDANCE[x.s.empNo] || {records:[]}).records.find(r=>r.date===x.date) || null;
        const l = newLeave(x, APPROVED_LEAVE, snapshotDay(raw));
        LEAVES.push(l);
        applyApprovedLeaveToAttendance(l);
      });
      env.scheduleSync();
      close();
      renderAdminLeave();
      alert(picked.length+' absence'+(picked.length>1?'s':'')+' marked as approved leave (paid, CL not used).');
    };
  };
  draw();
}
"""
rep("""and gives the CL back; a withdrawn Permission""",
    """and gives the CL back. <b>+ Approved leave for an absence</b> turns an absence in the same window into a paid leave day that does not use CL, or into a week off (withdraw it the same way); a withdrawn Permission""")
rep("""  l.status = 'Revoked';""", """  if(l.type===MANAGER_WO){
    // remove the planned week off, if it is still the one set for this request
    if(ROSTER[rosterKey(l.empNo, l.date)]===PLAN_OFF){
      let res = null;
      try{ res = await env.applyRosterPlan([{empNo: l.empNo, date: l.date, to: '', clear: true}]); }catch(e){ res = {failed: [{message: (e && e.message) || String(e)}]}; }
      if(res.failed.length){ if(btn) btn.disabled = false; alert('Could not remove the week off, so the approval was not withdrawn: '+res.failed[0].message); return; }
      note = 'The week off was removed from the Shift Planner.';
    } else note = 'The Shift Planner no longer has a week off on that day; nothing to remove.';
  }
  l.status = 'Revoked';""")
rep("""/* ---- Shift Planner ---- */""", AL.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 57. a lone evening punch starts a night shift only when a night shift is planned that day (or, with
#        nothing planned, for staff not on a General Shift) — shiftContext in punches.js. Otherwise it
#        is the OUT of a day with a missing IN, and the next morning stays an ordinary day. ──
rep_re(r"plan: planFor\(ROSTER, (empNo|s\.empNo)\)\}", r"plan: planFor(ROSTER, \1), ...shiftContext(findStaff(\1), SHIFT_MASTER)}", 4)
rep_re(r"normalizeAttendance\(ATTENDANCE, ([^;]*?), ROSTER\)", r"normalizeAttendance(ATTENDANCE, \1, ROSTER, SHIFT_MASTER)", 3)

# ── 58. Help in English and Tamil (src/hrms/helpContent.js) on every screen: a Help · உதவி button in the
#        top bar and on the sign-in card opens the help for the screen in view, the overall "About", or
#        every screen; "Print / Save as PDF" prints the whole help document with the Selvantra logo.
#        The logo (public/selvantra/) also shows on the sign-in page and in a "Powered by" line. ──
_old = """      <button class="iconbtn hidden" id="installAppBtn">Install app</button>"""
assert SHELL.count(_old) == 1
SHELL = SHELL.replace(_old, """      <button class="iconbtn help-btn" id="helpBtn" title="Help · உதவி" aria-label="Help">? <span>Help · உதவி</span></button>
""" + _old)
_old = """  <div id="modalRoot"></div>
</div>"""
assert SHELL.count(_old) == 1
SHELL = SHELL.replace(_old, """  <div id="modalRoot"></div>
  <div class="powered-by no-print"><img src="/selvantra/selvantra-mark.jpg" alt="" width="22" height="22"> Powered by <a href="https://selvantra.com" target="_blank" rel="noopener">Selvantra Technologies</a></div>
</div>""")
rep("""'<div class="auth-brand-foot">Powered by <a href="https://selvantra.com" target="_blank" rel="noopener">Selvantra Technologies</a></div>'+""",
    """'<div class="auth-brand-foot"><img class="auth-selvantra" src="/selvantra/selvantra-logo.jpg" alt="Selvantra Technologies"><span>Powered by <a href="https://selvantra.com" target="_blank" rel="noopener">Selvantra Technologies</a></span></div>'+""")
rep("""'<li>Signing in here signs this account out of any other device.</li>'+""",
    """'<li>Signing in here signs this account out of any other device.</li>'+
          '<li><button type="button" class="auth-help" id="authHelpBtn">? Help · உதவி</button></li>'+""")
rep("""'<footer class="auth-foot">&copy; 2026&ndash;2030 Selvantra Technologies""", """'<footer class="auth-foot"><img class="auth-foot-logo" src="/selvantra/selvantra-mark.jpg" alt="">&copy; 2026&ndash;2030 Selvantra Technologies""")
rep("""function wireAuthShell(){""", """function wireAuthShell(){
  const ah = document.getElementById('authHelpBtn');
  if(ah) ah.onclick = ()=> openHelp();""")
HB = """
/* ---- Help (English / Tamil) ---- */
let HELP_LANG = 'both', HELP_VIEW = 'screen';
try{ HELP_LANG = localStorage.getItem('hrHelpLang') || 'both'; }catch(e){}
const HELP_LOGO = '/selvantra/selvantra-logo.jpg';
function helpContext(){
  const view = currentView();
  return {view, signedIn: view==='admin' ? !!(adminLoggedIn && currentAdminAccount) : !!currentStaff,
    role: currentAdminAccount ? currentAdminAccount.role : '', adminTab, mastersSubTab, staffTab};
}
/* one help entry in the chosen language(s): English first, then Tamil */
function helpEntryHTML(key, lang){
  const h = HELP[key];
  if(!h) return '';
  const part = (l)=> '<div class="help-lang help-'+l+'"'+(l==='ta'?' lang="ta"':' lang="en"')+'>'+
    '<h4>'+escapeHTML(h.title[l])+'</h4>'+
    '<p>'+escapeHTML(h.intro[l])+'</p>'+
    (h.steps[l].length ? '<ol>'+h.steps[l].map(x=>'<li>'+escapeHTML(x)+'</li>').join('')+'</ol>' : '')+
    (h.tips[l].length ? '<div class="help-tips"><b>'+(l==='ta'?'குறிப்புகள்':'Tips')+'</b><ul>'+h.tips[l].map(x=>'<li>'+escapeHTML(x)+'</li>').join('')+'</ul></div>' : '')+
  '</div>';
  return '<section class="help-entry">'+(lang==='both' ? part('en')+part('ta') : part(lang))+'</section>';
}
function helpAllHTML(lang){
  return HELP_ORDER.map(k=>{
    const g = HELP_GROUPS.find(x=>x.before===k);
    const head = g ? '<h3 class="help-group">'+escapeHTML(lang==='ta' ? g.title.ta : lang==='en' ? g.title.en : g.title.en+' · '+g.title.ta)+'</h3>' : '';
    return head + helpEntryHTML(k, lang);
  }).join('');
}
function openHelp(){
  const key = helpKey(helpContext());
  const modalRoot = document.getElementById('modalRoot');
  const draw = ()=>{
    const body = HELP_VIEW==='about' ? helpEntryHTML('about', HELP_LANG) : HELP_VIEW==='all' ? helpAllHTML(HELP_LANG) : helpEntryHTML(key, HELP_LANG);
    modalRoot.innerHTML = ''+
    '<div class="modal-back" id="modalBack"><div class="modal help-modal" role="dialog" aria-label="Help">'+
      '<div class="modal-head"><div class="help-head"><img src="'+HELP_LOGO+'" alt="Selvantra Technologies" class="help-logo"><h3 style="font-size:15px;">Help · உதவி</h3></div><button class="closebtn" id="modalClose" aria-label="Close">&#10005;</button></div>'+
      '<div class="modal-body">'+
        '<div class="help-bar">'+
          '<div class="tabs" style="margin:0;">'+
            [['screen','This screen · இந்தத் திரை'],['about','About · பற்றி'],['all','All screens · அனைத்தும்']].map(x=>'<button data-help-view="'+x[0]+'" class="'+(HELP_VIEW===x[0]?'active':'')+'">'+x[1]+'</button>').join('')+
          '</div>'+
          '<div class="help-langs" role="group" aria-label="Language">'+
            [['both','English + தமிழ்'],['en','English'],['ta','தமிழ்']].map(x=>'<button data-help-lang="'+x[0]+'" class="'+(HELP_LANG===x[0]?'on':'')+'">'+x[1]+'</button>').join('')+
          '</div>'+
        '</div>'+
        '<div class="help-body'+(HELP_LANG==='both'?' help-both':'')+'">'+body+'</div>'+
        '<div class="help-foot"><button class="btn" id="helpPrintBtn">Print / Save as PDF — full help document</button>'+
          '<span class="hint" style="margin:0;">'+escapeHTML(versionLine())+' · Powered by Selvantra Technologies</span>'+
          '<button class="iconbtn" data-check-update>Check for update</button></div>'+
      '</div>'+
    '</div></div>';
    const close = ()=>{ modalRoot.innerHTML=''; };
    document.getElementById('modalClose').onclick = close;
    document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
    modalRoot.querySelectorAll('[data-help-view]').forEach(b=> b.onclick = ()=>{ HELP_VIEW = b.dataset.helpView; draw(); });
    modalRoot.querySelectorAll('[data-help-lang]').forEach(b=> b.onclick = ()=>{ HELP_LANG = b.dataset.helpLang; try{ localStorage.setItem('hrHelpLang', HELP_LANG); }catch(e){} draw(); });
    document.getElementById('helpPrintBtn').onclick = ()=> printHelpDocument(HELP_LANG);
  };
  HELP_VIEW = 'screen';
  draw();
}
/* the whole help as a document (every screen), printed from a hidden frame */
function printHelpDocument(lang){
  const css = 'body{font-family:"Noto Sans Tamil","Latha","Nirmala UI",system-ui,sans-serif;color:#0f172a;margin:24px;font-size:12.5px;line-height:1.55;}'+
    '.cover{text-align:center;margin-bottom:18px;} .cover img{width:220px;} .cover h1{font-size:22px;margin:8px 0 2px;} .cover p{margin:2px 0;color:#475569;}'+
    'h3.help-group{font-size:16px;border-bottom:2px solid #1e3a8a;color:#1e3a8a;padding-bottom:4px;margin:22px 0 8px;}'+
    '.help-entry{break-inside:avoid;margin:0 0 12px;padding:8px 10px;border:1px solid #e2e8f0;border-radius:8px;}'+
    '.help-both .help-entry{display:grid;grid-template-columns:1fr 1fr;gap:14px;}'+
    'h4{margin:0 0 4px;font-size:14px;color:#15803d;} p{margin:0 0 6px;} ol,ul{margin:0 0 6px 18px;padding:0;} .help-tips{color:#334155;}'+
    '.foot{margin-top:18px;text-align:center;color:#64748b;font-size:11px;} @page{margin:14mm;}';
  const html = '<!doctype html><html><head><meta charset="utf-8"><title>WestMed Payroll System — Help</title><style>'+css+'</style></head><body>'+
    '<div class="cover"><img src="'+location.origin+HELP_LOGO+'" alt="Selvantra Technologies">'+
      '<h1>WestMed Payroll System — Help · உதவிக் கையேடு</h1>'+
      '<p>English · தமிழ்</p><p>'+escapeHTML(versionText())+'</p></div>'+
    '<div class="'+(lang==='both'?'help-both':'')+'">'+helpAllHTML(lang)+'</div>'+
    '<div class="foot">© 2026–2030 Selvantra Technologies · selvantra.com</div></body></html>';
  const old = document.getElementById('helpPrintFrame');
  if(old) old.remove();
  const f = document.createElement('iframe');
  f.id = 'helpPrintFrame';
  f.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;';
  document.body.appendChild(f);
  const d = f.contentWindow.document;
  d.open(); d.write(html); d.close();
  const go = ()=>{ try{ f.contentWindow.focus(); f.contentWindow.print(); }catch(e){ alert('Could not open printing: '+(e && e.message || e)); } };
  const img = d.querySelector('img');
  if(img && !img.complete){ img.onload = go; img.onerror = go; } else setTimeout(go, 50);
}
"""
rep("""/* ---- Shift Planner ---- */""", HB.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")
rep("""const installBtn = document.getElementById('installAppBtn');""", """document.getElementById('helpBtn').onclick = ()=> openHelp();
const installBtn = document.getElementById('installAppBtn');""")

# ── 59. installing the app on phones (home-screen name "Selvantra HRMS", Selvantra icon — vite.config.ts):
#        an "Install the app · செயலியை நிறுவுக" card on the sign-in page and the staff dashboard (phones
#        only, hidden once installed or for 7 days after "Not now"); Android installs in one tap, iPhone
#        gets the Add to Home Screen steps in English and Tamil; administrators get the app link + QR. ──
rep("""'<main class="auth-main">'+""", """'<main class="auth-main">'+
        installCardHTML()+""")
rep("""'<div id="staffTabBody"></div>'+""", """installCardHTML()+
      '<div id="staffTabBody"></div>'+""")
rep("""document.getElementById('changePwBtn').onclick = ()=> openChangePasswordModal('staff');""",
    """document.getElementById('changePwBtn').onclick = ()=> openChangePasswordModal('staff');
  refreshInstallCard();""")
rep("""  if(ah) ah.onclick = ()=> openHelp();""", """  if(ah) ah.onclick = ()=> openHelp();
  refreshInstallCard();""")
rep("""  if(!isStandalone()) installBtn.classList.remove('hidden');
});""", """  if(!isStandalone()) installBtn.classList.remove('hidden');
  refreshInstallCard();
});""")
rep("""window.addEventListener('appinstalled', ()=>{ installBtn.classList.add('hidden'); deferredInstallPrompt = null; });""",
    """window.addEventListener('appinstalled', ()=>{ installBtn.classList.add('hidden'); deferredInstallPrompt = null; refreshInstallCard(); });""")
rep_re(r"""'<div class="modal-head"><h3 style="font-size:15px;">Add to Home Screen</h3>.*?no browser menu needed\.</p>'\+""",
    """'<div class="modal-head"><h3 style="font-size:15px;">Install Selvantra HRMS · செயலியை நிறுவுக</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;"><img src="/selvantra/icon-192.png" alt="" width="48" height="48" style="border-radius:12px;border:1px solid var(--line);"><b>Selvantra HRMS</b></div>'+
      '<p style="margin:0 0 4px;"><b>iPhone / iPad (Safari)</b></p>'+
      '<ol style="padding-left:20px; line-height:1.8; margin-top:0; list-style:decimal;">'+
        '<li>Tap the <b>Share</b> button (the square with an arrow) at the bottom of Safari.<br><span class="help-ta">Safari-இன் கீழே உள்ள <b>Share</b> (அம்புக்குறி உள்ள சதுரம்) பொத்தானை அழுத்துங்கள்.</span></li>'+
        '<li>Scroll down and tap <b>Add to Home Screen</b>.<br><span class="help-ta">கீழே நகர்த்தி <b>Add to Home Screen</b> என்பதை அழுத்துங்கள்.</span></li>'+
        '<li>Tap <b>Add</b>. The Selvantra icon appears on your home screen — open your attendance, leave and payslip from it.<br><span class="help-ta"><b>Add</b> அழுத்துங்கள். உங்கள் முகப்புத் திரையில் Selvantra ஐகான் வரும் — அதிலிருந்து உங்கள் வருகை, விடுப்பு, சம்பளச் சீட்டைத் திறக்கலாம்.</span></li>'+
      '</ol>'+
      '<p class="hint">Use Safari — Chrome on iPhone cannot add apps to the home screen. On Android, the Install button installs it directly.<br><span class="help-ta">Safari-ஐப் பயன்படுத்துங்கள். ஆண்ட்ராய்டில் Install பொத்தான் நேரடியாக நிறுவும்.</span></p>'+""")
rep("""    '<button class="iconbtn" id="adminChangePwBtn">Change password</button>'+""",
    """    (role==='admin' ? '<button class="iconbtn" id="adminAppLinkBtn" title="Link and QR code for staff to install the app">App link · QR</button>' : '')+
    '<button class="iconbtn" id="adminChangePwBtn">Change password</button>'+""")
rep("""  document.getElementById('adminChangePwBtn').onclick = ()=> openChangePasswordModal('admin');""",
    """  document.getElementById('adminChangePwBtn').onclick = ()=> openChangePasswordModal('admin');
  const appLinkBtn = document.getElementById('adminAppLinkBtn');
  if(appLinkBtn) appLinkBtn.onclick = ()=> openAppLinkModal();""")
PW = """
/* ---- Installing the app on phones ---- */
const INSTALL_SNOOZE_KEY = 'hrInstallSnoozeUntil';
function installPrompt(){ let p = null; try{ p = deferredInstallPrompt; }catch(e){} return p || window.__installPrompt || null; }
function isPhoneDevice(){ return /android|iphone|ipad|ipod|mobile/i.test(navigator.userAgent) || (navigator.platform==='MacIntel' && navigator.maxTouchPoints>1) || window.matchMedia('(max-width: 900px) and (pointer: coarse)').matches; }
function installSnoozed(){ try{ return Number(localStorage.getItem(INSTALL_SNOOZE_KEY) || 0) > Date.now(); }catch(e){ return false; } }
function canOfferInstall(){ return !isStandalone() && isPhoneDevice() && !installSnoozed() && (!!installPrompt() || isIOS()); }
function installCardHTML(){
  return '<div class="install-card no-print" id="installCard" hidden>'+
    '<img src="/selvantra/icon-192.png" alt="" width="44" height="44">'+
    '<div class="install-text"><b>Install the app · செயலியை நிறுவுக</b>'+
      '<span>Open your attendance, leave and payslip in one tap. · உங்கள் வருகை, விடுப்பு, சம்பளச் சீட்டை ஒரே தொடுதலில் திறக்கலாம்.</span></div>'+
    '<div class="install-actions"><button type="button" class="btn sm" id="installCardBtn">Install · நிறுவு</button>'+
      '<button type="button" class="install-later" id="installCardLater">Not now</button></div>'+
  '</div>';
}
function refreshInstallCard(){
  const card = document.getElementById('installCard');
  if(!card) return;
  card.hidden = !canOfferInstall();
  const go = document.getElementById('installCardBtn');
  if(go) go.onclick = ()=> installNow();
  const later = document.getElementById('installCardLater');
  if(later) later.onclick = ()=>{ try{ localStorage.setItem(INSTALL_SNOOZE_KEY, String(Date.now() + 7*24*3600*1000)); }catch(e){} card.hidden = true; };
}
async function installNow(){
  const p = installPrompt();
  if(p){
    p.prompt();
    try{ await p.userChoice; }catch(e){}
    try{ deferredInstallPrompt = null; }catch(e){}
    window.__installPrompt = null;
    refreshInstallCard();
    return;
  }
  openIOSInstallModal();
}
/* administrators: the link and QR code to send to staff */
async function openAppLinkModal(){
  const link = location.origin + '/install';
  const msg = 'Install Selvantra HRMS (WestMed attendance, leave and payslip): ' + link + ' — open it on your phone and tap Install (iPhone: Safari → Share → Add to Home Screen). Sign in with your Staff Code. / செயலியை நிறுவ இந்த இணைப்பைத் திறந்து Install அழுத்துங்கள்; உங்கள் ஸ்டாஃப் கோடு மூலம் உள்நுழையுங்கள்.';
  let qrSvg = '', qrUrl = '';
  try{
    const mod = await import('qrcode-generator');
    const qrcode = mod.default || mod;
    const qr = qrcode(0, 'M'); qr.addData(link); qr.make();
    qrSvg = qr.createSvgTag({cellSize: 6, margin: 4, scalable: true});
    qrUrl = qr.createDataURL(10, 4);
  }catch(e){ qrSvg = '<div class="note">Could not draw the QR code.</div>'; }
  const modalRoot = document.getElementById('modalRoot');
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal narrow">'+
    '<div class="modal-head"><h3 style="font-size:15px;">App link for staff · செயலி இணைப்பு</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div class="hint" style="margin-bottom:8px;">Staff scan this QR code or open this install link on their phone, then follow the one or two steps shown for their phone. The app appears as <b>Selvantra HRMS</b> with the Selvantra icon and opens on their own dashboard.<br><span class="help-ta">ஊழியர்கள் இந்த QR குறியீட்டை ஸ்கேன் செய்து அல்லது இணைப்பைத் திறந்து <b>Install</b> அழுத்தலாம்.</span></div>'+
      '<div class="app-qr">'+qrSvg+'</div>'+
      '<div class="mono" style="text-align:center;margin:6px 0 12px;word-break:break-all;">'+escapeHTML(link)+'</div>'+
      '<div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center;">'+
        '<button class="btn sm" id="appLinkCopy">Copy message</button>'+
        '<a class="iconbtn" id="appLinkWa" href="https://wa.me/?text='+encodeURIComponent(msg)+'" target="_blank" rel="noopener">Share on WhatsApp</a>'+
        (qrUrl ? '<a class="iconbtn" href="'+qrUrl+'" download="selvantra-hrms-qr.gif">Download QR</a>' : '')+
      '</div>'+
      '<div class="error-text" id="appLinkMsg" style="text-align:center;"></div>'+
    '</div>'+
  '</div></div>';
  const close = ()=>{ modalRoot.innerHTML=''; };
  document.getElementById('modalClose').onclick = close;
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
  document.getElementById('appLinkCopy').onclick = async ()=>{
    const out = document.getElementById('appLinkMsg');
    try{ await navigator.clipboard.writeText(msg); out.style.color = 'var(--teal)'; out.textContent = 'Copied — paste it in WhatsApp or SMS.'; }
    catch(e){ out.textContent = 'Could not copy — select the link above instead.'; }
  };
}
"""
rep("""/* ---- Shift Planner ---- */""", PW.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 60. the staff portal on phones (≤720px, root class staff-phone): a compact header (no Staff/Admin
#        switch for plain staff, no version line), a bottom tab bar, a Today card with the next 7 days of
#        shifts (staffToday.js), and cards instead of wide tables for days, tasks and leave. Desktop is
#        unchanged. Also: "Net Payable" is no longer shown in red. ──
rep("""function renderStaffDashboard(){
  root.classList.remove('hr-auth');""", """function renderStaffDashboard(){
  root.classList.remove('hr-auth');
  root.classList.toggle('staff-phone', staffPhone());
  root.classList.toggle('staff-only', !currentAdminAccount);""")
rep("""function renderAdmin(){""", """function renderAdmin(){
  root.classList.remove('staff-phone');""")
rep_re(r"""'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;" class="no-print">'\+(\s*)'<div class="section-title" style="margin:0;">My Workspace</div>'\+(.*?)'<button class="iconbtn" id="logoutBtn">Sign out</button>'\+(\s*)'</div>'\+(\s*)'</div>'\+""",
  r"""(staffPhone() ? phoneHead(result.emp) : '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;" class="no-print">'+\1'<div class="section-title" style="margin:0;">My Workspace</div>'+\2'<button class="iconbtn" id="logoutBtn">Sign out</button>'+\3'</div>'+\4'</div>')+""")
rep("""label:({overview:'Overview', ledger:(staffSalaryHidden() ? 'My Attendance' : 'My Shift & Salary'), tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t]})),""",
    """label: navLabel(t, ({overview:'Overview', ledger:(staffSalaryHidden() ? 'My Attendance' : 'My Shift & Salary'), tasks:'My Tasks', leave:'Leave & Permission', payslip:'Payslip'})[t])})),""")
rep("""    body.innerHTML = ''+
      profileAndStats(result, hideSal)+
      (coveringFor.length""", """    body.innerHTML = ''+
      (staffPhone() ? todayCard(result) : '')+
      profileAndStats(result, hideSal)+
      (coveringFor.length""")
rep("""body.innerHTML = profileAndStats(result, hideSal) + attendanceTable(result, hideSal) +""",
    """body.innerHTML = (staffPhone() ? attendanceCards(result, hideSal) : profileAndStats(result, hideSal) + attendanceTable(result, hideSal)) +""")
rep_re(r"""body\.innerHTML = ('<div class="tbl-scroll"><table><thead><tr><th>ID</th><th>Task</th>.*?'</tbody></table></div>')\+""",
    r"""body.innerHTML = (staffPhone() ? taskCards(myTasks, taskActions) : \1)+""")
rep_re(r"""('<div class="tbl-scroll"><table class="narrow"><thead><tr><th>ID</th><th>Type</th><th>Date</th><th>Reason</th><th>Reporting Manager</th><th>Alternative employee</th><th>Status</th></tr></thead><tbody>'\+.*?'</tbody></table></div>');""",
    r"""(staffPhone() ? leaveCards(myLeaves) : \1);""")
rep("""((summary.totalDeduction+summary.statutoryDeduction)>0.5 ? '<span class="badge rose">Net Payable '""",
    """((summary.totalDeduction+summary.statutoryDeduction)>0.5 ? '<span class="badge slate">Net Payable '""")
PH = r"""
/* ---- The staff portal on phones ---- */
const PHONE_MQ = window.matchMedia('(max-width: 720px)');
function staffPhone(){ return PHONE_MQ.matches; }
try{ PHONE_MQ.addEventListener('change', ()=>{ if(currentStaff && !staffView.classList.contains('hidden')) renderStaffDashboard(); }); }catch(e){}
const NAV_ICONS = {
  overview:'<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
  ledger:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  tasks:'<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2"/>',
  leave:'<path d="M4 20c8 0 14-6 16-16C10 6 4 12 4 20z"/><path d="M4 20l8-8"/>',
  payslip:'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
};
const NAV_SHORT = {overview:'Home', ledger:'Attendance', tasks:'Tasks', leave:'Leave', payslip:'Payslip'};
function navLabel(key, long){
  return '<span class="tn-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+(NAV_ICONS[key]||'')+'</svg></span>'+
    '<span class="tn-long">'+long+'</span><span class="tn-short">'+(NAV_SHORT[key]||long)+'</span>';
}
function phoneHead(emp){
  return '<div class="sp-head no-print">'+
    '<div class="sp-who"><b>'+escapeHTML(emp.name)+'</b><span>'+escapeHTML(emp.empNo)+(desgName(emp.designation) ? ' &middot; '+escapeHTML(desgName(emp.designation)) : '')+'</span></div>'+
    '<details class="sp-menu"><summary aria-label="My account">'+
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg></summary>'+
      '<div class="sp-menu-list"><button class="iconbtn" id="changePwBtn">Change password</button><button class="iconbtn" id="logoutBtn">Sign out</button>'+
        '<button class="iconbtn" data-check-update>Check for update</button>'+
        '<div class="sp-ver">'+escapeHTML(versionLine())+'</div></div>'+
    '</details>'+
  '</div>';
}
function shiftTimes(sh){ return sh ? escapeHTML(sh.name)+(sh.start ? ' &middot; <span class="mono">'+sh.start+(sh.end ? '–'+sh.end : '')+'</span>' : '') : ''; }
function planText(d){
  if(d.kind==='holiday') return '<span class="dp-holiday">Holiday &middot; '+escapeHTML(d.holiday)+'</span>';
  if(d.kind==='leave') return '<span class="dp-leave">'+escapeHTML(leaveTypeLabel(d.leaveType))+'</span>';
  if(d.kind==='off') return '<span class="dp-off">Week off &middot; வார விடுமுறை</span>';
  if(d.kind==='none') return '<span class="hint" style="margin:0;">No shift planned</span>';
  return shiftTimes(shiftByCode(d.code)) || escapeHTML(d.code);
}
/* Today + the next 7 days (Shift Planner, holidays, approved leave; else the usual shift) */
function todayCard(result){
  const emp = result.emp, today = todayISO();
  const ctx = {roster: ROSTER, holidays: HOLIDAYS, leaves: LEAVES};
  const plan = upcomingDays(emp, addDaysISO(today, -1), 1, ctx)[0];
  const r = result.rows.find(x=>x.date===today);
  let now = '';
  if(r && r.status==='P'){
    const g = r.shift ? (r.shift.allowedLateMin ?? 15) : 15;
    now = '<div class="tc-punch"><span class="mono">IN '+(r.inTime||'—')+(r.outTime ? ' &middot; OUT '+r.outTime : '')+'</span>'+
      (r.lateMin>g ? '<span class="late-flag">Late '+fmtMin(r.lateMin)+'</span>' : '<span class="tc-ok">On time ✓</span>')+'</div>';
  } else if(r){
    now = '<div class="tc-punch">'+statusPill(r.status)+'</div>';
  } else {
    now = '<div class="hint" style="margin:6px 0 0;">Your punches for today appear after HR imports the attendance. · இன்றைய பதிவுகள் HR ஏற்றிய பிறகு தெரியும்.</div>';
  }
  const next = upcomingDays(emp, today, 7, ctx);
  return '<div class="today-card">'+
    '<div class="tc-label">Today · இன்று &middot; '+dayName(today)+' '+fmtDate(today)+'</div>'+
    '<div class="tc-shift">'+(r && r.status==='P' && r.shift ? shiftTimes(r.shift) : planText(plan))+'</div>'+now+
    '<div class="tc-next-title">Next 7 days · அடுத்த 7 நாட்கள்</div>'+
    '<ul class="tc-next">'+next.map(d=>'<li class="dp-'+d.kind+'"><span class="tc-day">'+dayName(d.date)+' <b>'+fmtDate(d.date)+'</b></span><span class="tc-what">'+planText(d)+(d.kind==='shift' && !d.planned ? ' <span class="tc-usual">usual</span>' : '')+'</span></li>').join('')+'</ul>'+
    '<div class="hint" style="margin:6px 0 0;">From the Shift Planner; "usual" = your regular shift until your manager plans the day.</div>'+
  '</div>';
}
function addDaysISO(iso, n){ const [y,m,d] = iso.split('-').map(Number); const t = new Date(Date.UTC(y, m-1, d+n)); return t.toISOString().slice(0,10); }
/* every day of the pay cycle as a card, newest first */
function attendanceCards(result, hideSal){
  const rows = result.rows.slice().reverse();
  const late = rows.filter(r=> r.status==='P' && r.lateMin > (r.shift ? (r.shift.allowedLateMin ?? 15) : 15)).length;
  const absent = rows.filter(r=> r.status==='A').length;
  const head = '<div class="dc-summary"><span><b>'+result.summary.presentDays+'</b> present</span><span><b>'+late+'</b> late</span><span><b>'+absent+'</b> absent</span>'+
    (hideSal ? '' : '<span>Net <b>'+fmtMoney(result.summary.finalNet)+'</b></span>')+'</div>';
  if(!rows.length) return head+'<div class="note">No attendance imported for this pay cycle yet.</div>';
  return head + rows.map(r=>{
    const g = r.shift ? (r.shift.allowedLateMin ?? 15) : 15;
    const isLate = r.status==='P' && r.lateMin>g;
    const flags = [];
    if(isLate) flags.push('<span class="late-flag">Late '+fmtMin(r.lateMin)+'</span>');
    else if(r.status==='P' && r.lateMin>0) flags.push('<span class="grace-flag">'+fmtMin(r.lateMin)+' (grace)</span>');
    if(r.permUsed) flags.push('<span class="badge slate">Permission '+fmtMin(r.permUsed)+'</span>');
    if(r.otMin>0) flags.push('<span class="badge teal">OT '+fmtMin(r.otMin)+'</span>');
    if(!hideSal && r.deduction>0.5) flags.push('<span class="late-flag">−'+fmtMoney(r.deduction)+'</span>');
    return '<div class="day-card st-'+r.status+(isLate?' is-late':'')+'">'+
      '<div class="dc-top"><span class="dc-date">'+dayName(r.date)+' <b>'+fmtDate(r.date)+'</b></span>'+statusPill(r.status)+'</div>'+
      (r.shift ? '<div class="dc-line">'+shiftTimes(r.shift)+(r.shiftOverridden ? ' <span class="badge amber" style="padding:1px 6px;font-size:10px;">planned</span>' : '')+'</div>' : '')+
      ((r.inTime || r.outTime) ? '<div class="dc-line mono">IN '+(r.inTime||'—')+' &middot; OUT '+(r.outTime||'—')+'</div>' : '')+
      (flags.length ? '<div class="dc-flags">'+flags.join('')+'</div>' : '')+
      (r.note ? '<div class="dc-note">'+r.note+'</div>' : '')+
    '</div>';
  }).join('');
}
function taskCards(tasks, actions){
  if(!tasks.length) return '<div class="note">No tasks assigned.</div>';
  return tasks.map(t=>{
    const by = findStaff(t.assignedBy);
    return '<div class="day-card">'+
      '<div class="dc-top"><b>'+escapeHTML(t.title)+'</b>'+statusPill(t.status)+'</div>'+
      (t.description ? '<div class="dc-note">'+escapeHTML(t.description)+'</div>' : '')+
      '<div class="dc-line">Due <b>'+fmtDate(t.dueDate)+'</b> &middot; <span class="prio-'+t.priority+'">'+t.priority+'</span> &middot; from '+escapeHTML(by ? by.name : (accountName(t.assignedBy) || t.assignedBy || '—'))+'</div>'+
      (t.employeeResponseNote ? '<div class="dc-note">Note: '+escapeHTML(t.employeeResponseNote)+'</div>' : '')+
      (t.reviewNote ? '<div class="dc-note">Review: '+escapeHTML(t.reviewNote)+'</div>' : '')+
      '<div class="dc-actions">'+actions(t)+'</div>'+
    '</div>';
  }).join('');
}
function leaveCards(leaves){
  if(!leaves.length) return '<div class="note">No requests yet.</div>';
  return leaves.slice().sort((a,b)=> (b.date||'').localeCompare(a.date||'')).map(l=>{
    const alt = findStaff(l.altEmpNo);
    return '<div class="day-card">'+
      '<div class="dc-top"><span><b>'+escapeHTML(leaveTypeLabel(l.type))+'</b> &middot; '+fmtDate(l.date)+(l.hours ? ' &middot; '+l.hours+'h' : '')+'</span>'+statusPill(l.status)+'</div>'+
      (l.reason ? '<div class="dc-note">'+escapeHTML(l.reason)+'</div>' : '')+
      (alt ? '<div class="dc-line">Covering: '+escapeHTML(alt.name)+'</div>' : '')+
      (l.decidedBy ? '<div class="dc-line hint" style="margin:0;">'+(l.status==='Rejected' ? 'Rejected' : 'Approved')+' by '+escapeHTML(l.decidedBy)+' &middot; '+fmtDate(l.decidedOn)+'</div>' : '')+
      (l.status==='Revoked' && l.revokedBy ? '<div class="dc-line" style="color:var(--rose);">Withdrawn by '+escapeHTML(l.revokedBy)+(l.revokeReason ? ' — '+escapeHTML(l.revokeReason) : '')+'</div>' : '')+
    '</div>';
  }).join('');
}
"""
rep("""/* ---- Shift Planner ---- */""", PH.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 61. Tamil for the employee screens (staffTamil.js) and leave updates (staffNotices.js).
#        A தமிழ் / English button (top bar on the staff screens, and the sign-in card) switches the
#        staff portal; a MutationObserver translates whatever the staff screens render. Leave decisions
#        since the employee last looked show on Home and as a count on the Leave tab. ──
_old = """      <button class="iconbtn help-btn" id="helpBtn\""""
assert SHELL.count(_old) == 1
SHELL = SHELL.replace(_old, """      <button class="iconbtn lang-btn" id="langBtn" data-lang-toggle data-no-ta hidden>தமிழ்</button>
""" + _old)
rep("""  root.classList.toggle('staff-only', !currentAdminAccount);""", """  root.classList.toggle('staff-only', !currentAdminAccount);
  showLangBtn(true);""")
rep("""  root.classList.remove('staff-phone');""", """  root.classList.remove('staff-phone');
  showLangBtn(false);""")
rep("""  const myLeaves = LEAVES.filter(l=>l.empNo===currentStaff);""", """  const myLeaves = LEAVES.filter(l=>l.empNo===currentStaff);
  if(staffTab==='leave') markLeaveSeen(myLeaves);
  const leaveNews = staffTab==='leave' ? [] : leaveNewsFor(myLeaves);""")
rep("""payslip:'Payslip'})[t])})),""", """payslip:'Payslip'})[t]) + (t==='leave' && leaveNews.length ? '<span class="tn-badge" aria-label="'+leaveNews.length+' new">'+leaveNews.length+'</span>' : '')})),""")
rep("""      (staffPhone() ? todayCard(result) : '')+""", """      leaveNewsHTML(leaveNews)+
      (staffPhone() ? todayCard(result) : '')+""")
rep("""'<div class="footnote">Open tasks: '+openTasks+' &middot; Leave/permission requests filed this cycle: '+myLeaves.length+'</div>';""",
    """'<div class="footnote">Open tasks: '+openTasks+' &middot; Leave/permission requests filed this cycle: '+myLeaves.length+'</div>';
    wireLeaveNews(body, myLeaves);""")
rep("""          '<li><button type="button" class="auth-help" id="authHelpBtn">? Help · உதவி</button></li>'+""",
    """          '<li><button type="button" class="auth-help" id="authHelpBtn">? Help · உதவி</button></li>'+
          '<li><button type="button" class="auth-help" id="authLangBtn" data-lang-toggle data-no-ta>'+(STAFF_LANG==='ta' ? 'English' : 'தமிழ்')+'</button></li>'+""")
rep("""  if(ah) ah.onclick = ()=> openHelp();""", """  if(ah) ah.onclick = ()=> openHelp();
  ensureLangObserver(); wireLangButtons();""")
TB = r"""
/* ---- Tamil for the employee screens ---- */
let STAFF_LANG = 'en';
try{ STAFF_LANG = localStorage.getItem('hrStaffLang')==='ta' ? 'ta' : 'en'; }catch(e){}
let langObserving = false;
function langLabel(){ return STAFF_LANG==='ta' ? 'English' : 'தமிழ்'; }
function staffViewActive(){ return !staffView.classList.contains('hidden'); }
function wireLangButtons(){
  document.querySelectorAll('[data-lang-toggle]').forEach(b=>{
    b.textContent = langLabel();
    b.title = STAFF_LANG==='ta' ? 'Switch to English' : 'தமிழில் பார்க்க';
    b.onclick = ()=> setStaffLang(STAFF_LANG==='ta' ? 'en' : 'ta');
  });
}
function showLangBtn(on){ const b = document.getElementById('langBtn'); if(b) b.hidden = !on; if(on){ ensureLangObserver(); wireLangButtons(); } }
function setStaffLang(lang){
  STAFF_LANG = lang;
  try{ localStorage.setItem('hrStaffLang', lang); }catch(e){}
  wireLangButtons();
  if(staffViewActive()){ currentStaff ? renderStaffDashboard() : renderStaffLogin(); }
}
function translateStaff(node){
  if(STAFF_LANG!=='ta' || !node) return;
  const skip = (el)=> !el || !!(el.closest && el.closest('.help-modal, .install-card, script, style, [data-no-ta]'));
  if(node.nodeType===3){ if(!skip(node.parentElement)){ const r = translateText(node.nodeValue); if(r!==null) node.nodeValue = r; } return; }
  if(node.nodeType!==1 || skip(node)) return;
  const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
  const list = [];
  while(w.nextNode()) list.push(w.currentNode);
  list.forEach(t=>{ if(skip(t.parentElement)) return; const r = translateText(t.nodeValue); if(r!==null) t.nodeValue = r; });
  node.querySelectorAll('[placeholder]').forEach(e=>{ if(skip(e)) return; const r = translateText(e.getAttribute('placeholder')); if(r!==null) e.setAttribute('placeholder', r); });
}
function ensureLangObserver(){
  if(langObserving) return;
  langObserving = true;
  const obs = new MutationObserver(muts=>{
    if(STAFF_LANG!=='ta' || !staffViewActive()) return;
    muts.forEach(m=> m.addedNodes.forEach(n=> translateStaff(n)));
  });
  ['staffView','topNav','modalRoot'].forEach(id=>{ const el = document.getElementById(id); if(el) obs.observe(el, {childList:true, subtree:true}); });
  if(STAFF_LANG==='ta' && staffViewActive()){ ['staffView','topNav','modalRoot'].forEach(id=> translateStaff(document.getElementById(id))); }
}

/* ---- Leave updates for the employee (seen per device) ---- */
function leaveSeenKey(){ return 'hrLeaveSeen:'+currentStaff; }
function leaveSeen(){ try{ return JSON.parse(localStorage.getItem(leaveSeenKey()) || '{}') || {}; }catch(e){ return {}; } }
function saveLeaveSeen(m){ try{ localStorage.setItem(leaveSeenKey(), JSON.stringify(m)); }catch(e){} }
function leaveNewsFor(myLeaves){ return leaveUpdates(myLeaves, leaveSeen(), todayISO()); }
function markLeaveSeen(myLeaves){ const u = leaveNewsFor(myLeaves); if(u.length) saveLeaveSeen(markSeen(leaveSeen(), u)); }
function leaveNewsHTML(news){
  if(!news.length) return '';
  return '<div class="leave-news no-print"><div class="ln-title">Leave updates</div>'+
    news.map(u=>{
      const t = updateText(u, dayName(u.date)+' '+fmtDate(u.date));
      return '<div class="ln-item ln-'+t.tone+'"><span>'+escapeHTML(STAFF_LANG==='ta' ? t.ta : t.en)+'</span>'+
        '<button type="button" class="ln-x" data-news-dismiss="'+escapeAttr(u.id)+'" aria-label="Dismiss">✕</button></div>';
    }).join('')+
    '<button type="button" class="iconbtn" data-news-view>View</button></div>';
}
function wireLeaveNews(body, myLeaves){
  body.querySelectorAll('[data-news-dismiss]').forEach(b=> b.onclick = ()=>{
    saveLeaveSeen(markSeen(leaveSeen(), leaveNewsFor(myLeaves).filter(x=>x.id===b.dataset.newsDismiss)));
    renderStaffDashboard();
  });
  const v = body.querySelector('[data-news-view]');
  if(v) v.onclick = ()=>{ staffTab = 'leave'; renderStaffDashboard(); };
}
"""
rep("""/* ---- Shift Planner ---- */""", TB.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 62. the installed version, visible to staff: "Version v1.1.0.26 · Released 15 Nov 2026" in the phone
#        account menu, under the desktop staff header and in Help, each with "Check for update" (HrmsApp
#        listens for the hr-check-update event: updates now if there is a newer version, else says so). ──
rep("""  showLangBtn(true);""", """  showLangBtn(true);
  wireUpdateChecks();""")
rep("""    document.getElementById('helpPrintBtn').onclick = ()=> printHelpDocument(HELP_LANG);""",
    """    document.getElementById('helpPrintBtn').onclick = ()=> printHelpDocument(HELP_LANG);
    wireUpdateChecks();""")
rep("""      '<div id="staffTabBody"></div>'+""", """      '<div id="staffTabBody"></div>'+
      (staffPhone() ? '' : '<div class="staff-ver no-print">'+escapeHTML(versionLine())+' · <button type="button" class="auth-help" data-check-update>Check for update</button></div>')+""")
VB = """
/* ---- Version shown to staff ---- */
function versionLine(){
  const b = env.build || {};
  if(!b.version) return '';
  const d = b.releasedAt ? new Date(b.releasedAt) : null;
  const when = d && !isNaN(d.getTime()) ? d.toLocaleDateString('en-IN', {day:'2-digit', month:'short', year:'numeric'}) : '';
  return 'Version v'+b.version+(when ? ' · Released '+when : '');
}
function wireUpdateChecks(){
  document.querySelectorAll('[data-check-update]').forEach(b=> b.onclick = ()=>{ b.disabled = true; window.dispatchEvent(new Event('hr-check-update')); setTimeout(()=>{ b.disabled = false; }, 3000); });
}
"""
rep("""/* ---- Shift Planner ---- */""", VB.lstrip('\n') + """\n/* ---- Shift Planner ---- */""")

# ── 63. staff who report to the top administrator (reporting_manager '@top', no staff code) can apply for
#        leave: the form shows the administrator as approver and the request goes to administrators. ──
rep("""  const sameUnitStaff = STAFF.filter(s=>s.unitCode===emp.unitCode && s.empNo!==empNo);""",
    """  const sameUnitStaff = STAFF.filter(s=>s.unitCode===emp.unitCode && s.empNo!==empNo);
  if(!myMgr && emp.reportingManager===TOP_MGR) myMgr = {empNo: TOP_MGR, name: topMgrLabel()};""")
rep_re(r"const myMgr = \(emp\.reportingManager && findStaff\(emp\.reportingManager\) && findStaff\(emp\.reportingManager\)\.active!==false\) \? findStaff\(emp\.reportingManager\) : null;\n(\s*)const sameUnitStaff",
       r"let myMgr = (emp.reportingManager && findStaff(emp.reportingManager) && findStaff(emp.reportingManager).active!==false) ? findStaff(emp.reportingManager) : null;\n\1const sameUnitStaff")
rep("""(myMgr ? '<option value="'+myMgr.empNo+'" selected>'+escapeHTML(myMgr.name)+' ('+myMgr.empNo+')</option>'""",
    """(myMgr ? '<option value="'+escapeAttr(myMgr.empNo)+'" selected>'+escapeHTML(myMgr.name)+(myMgr.empNo===TOP_MGR ? '' : ' ('+myMgr.empNo+')')+'</option>'""")

# ── 64. reporting managers through the shift plan file (administrators): the export names the top
#        administrator for staff who report to them, the Reporting Manager column is editable in admin
#        .xlsx files, and an admin upload shows and saves reporting-manager changes (managerResolver). ──
rep("""      names: {unit: unitName, designation: desgName, manager: (c)=>{ const m = findStaff(c); return m ? m.name : ''; }},""",
    """      names: {unit: unitName, designation: desgName, manager: (c)=>{ if(c===TOP_MGR) return (PAYROLL_SETTINGS && PAYROLL_SETTINGS.topReportingManager) || 'Top administrator'; const m = findStaff(c); return m ? m.name : ''; }},""")
rep("""f.writePlanXlsx(buildPlanBook(opts), {choices: planChoices(activeOnly(SHIFT_MASTER))})""",
    """f.writePlanXlsx(buildPlanBook(opts), {choices: planChoices(activeOnly(SHIFT_MASTER)), editManager: !plannerIsManager()})""")
rep("""        allowedFor: (sh, s)=> shiftAllowedFor(sh, s)});""",
    """        allowedFor: (sh, s)=> shiftAllowedFor(sh, s),
        resolveManager: isMgr ? null : managerResolver(STAFF, PAYROLL_SETTINGS && PAYROLL_SETTINGS.topReportingManager)});""")
rep("""  const staffChanged = new Set(r.changes.map(c=>c.empNo)).size;
  const fatal = !r.changes.length && !r.conflicts.length;""",
    """  const staffChanged = new Set(r.changes.map(c=>c.empNo)).size;
  const mgrChanges = r.managerChanges || [];
  const fatal = !r.changes.length && !r.conflicts.length && !mgrChanges.length;
  const mgrName = (c)=> !c ? '(none)' : c===TOP_MGR ? topMgrLabel() : ((findStaff(c)||{}).name || c);""")
rep("""    (r.changes.length ? '<div class="section-title" style="margin-top:12px;">Changes</div>'+""",
    """    (mgrChanges.length ? '<div class="section-title" style="margin-top:12px;">Reporting manager changes ('+mgrChanges.length+')</div>'+
      '<div class="tbl-scroll" style="max-height:200px;"><table class="narrow"><thead><tr><th>Code</th><th>Name</th><th>Reporting manager now → file</th></tr></thead><tbody>'+
      mgrChanges.map(c=>'<tr><td class="mono">'+escapeHTML(c.empNo)+'</td><td>'+escapeHTML(c.name)+'</td><td>'+escapeHTML(mgrName(c.from))+' → <b>'+escapeHTML(mgrName(c.to))+'</b></td></tr>').join('')+
      '</tbody></table></div>' : '')+
    (r.changes.length ? '<div class="section-title" style="margin-top:12px;">Changes</div>'+""")
rep("""    if(!list.length){ alert('Nothing to save — tick the box to use the file\\'s shifts for the changed days.'); return; }
    apply.disabled = true; apply.textContent = 'Saving '+list.length+' days…';
    try{
      const res = await env.applyRosterPlan(list);""",
    """    if(!list.length && !mgrChanges.length){ alert('Nothing to save — tick the box to use the file\\'s shifts for the changed days.'); return; }
    apply.disabled = true; apply.textContent = 'Saving…';
    try{
      // reporting managers: Staff Master (saved with the next sync)
      mgrChanges.forEach(c=>{ const st = findStaff(c.empNo); if(st) st.reportingManager = c.to; });
      if(mgrChanges.length) env.scheduleSync();
      const res = list.length ? await env.applyRosterPlan(list) : {saved: 0, failed: []};""")
rep("""      box.innerHTML = '<div class="ns-bulk-panel"><b>Saved '+res.saved+' day'+(res.saved===1?'':'s')+'.</b>'+""",
    """      box.innerHTML = '<div class="ns-bulk-panel"><b>Saved '+res.saved+' day'+(res.saved===1?'':'s')+(mgrChanges.length ? ' and '+mgrChanges.length+' reporting manager change'+(mgrChanges.length===1?'':'s') : '')+'.</b>'+""")

# ── 65. two weekly-off days in a row (any neighbouring pair, Staff Master and the Weekly off dialog) and
#        hours worked (workHours.js): an Hours column and day-card line, "Hours worked" on every staff page
#        (employee, manager and admin explorer) and in the Shift Ledger. ──
_pairs = "['Sat','Saturday'],['Sat,Sun','Sat + Sun'],['Sun,Mon','Sun + Mon'],['Mon,Tue','Mon + Tue'],['Tue,Wed','Tue + Wed'],['Wed,Thu','Wed + Thu'],['Thu,Fri','Thu + Fri'],['Fri,Sat','Fri + Sat']]"
rep("""['Sat','Saturday'],['Sat,Sun','Sat + Sun']]""", _pairs, 2)
rep("""['','Sun','Mon','Tue','Wed','Thu','Fri','Sat','Sat,Sun']""", """['','Sun','Mon','Tue','Wed','Thu','Fri','Sat','Sat,Sun','Sun,Mon','Mon,Tue','Tue,Wed','Wed,Thu','Thu,Fri','Fri,Sat']""")
rep("""presentDays: rows.filter(r=>r.status==='P').length,""", """presentDays: rows.filter(r=>r.status==='P').length,
    workedMin: rows.reduce((t,r)=> t + (r.status==='P' ? minutesWorked(r.inTime, r.outTime) : 0), 0),""")
rep("""stat('Present days', summary.presentDays+' / '+ env.cycle.dates.length)+""", """stat('Present days', summary.presentDays+' / '+ env.cycle.dates.length)+
    stat('Hours worked', fmtHours(summary.workedMin || 0))+""")
rep("""<th>In</th><th>Out</th><th>Late</th><th>Permission</th><th>OT</th>""", """<th>In</th><th>Out</th><th>Hours</th><th>Late</th><th>Permission</th><th>OT</th>""")
rep("""'<td class="mono">'+(r.outTime||'—')+'</td>'+""", """'<td class="mono">'+(r.outTime||'—')+'</td>'+
      '<td class="mono">'+(r.status==='P' && minutesWorked(r.inTime, r.outTime) ? fmtHours(minutesWorked(r.inTime, r.outTime)) : '—')+'</td>'+""")
rep("""<th>Late</th><th>CL used</th><th>Permission used</th>""", """<th>Hours worked</th><th>Late</th><th>CL used</th><th>Permission used</th>""")
rep("""'<td class="mono">'+r.summary.lateDays+'</td>'+""", """'<td class="mono">'+fmtHours(r.summary.workedMin || 0)+'</td>'+
      '<td class="mono">'+r.summary.lateDays+'</td>'+""")
rep("""((r.inTime || r.outTime) ? '<div class="dc-line mono">IN '+(r.inTime||'—')+' &middot; OUT '+(r.outTime||'—')+'</div>' : '')+""",
    """((r.inTime || r.outTime) ? '<div class="dc-line mono">IN '+(r.inTime||'—')+' &middot; OUT '+(r.outTime||'—')+(minutesWorked(r.inTime, r.outTime) ? ' &middot; '+fmtHours(minutesWorked(r.inTime, r.outTime)) : '')+'</div>' : '')+""")
rep("""(hideSal ? '' : '<span>Net <b>'+fmtMoney(result.summary.finalNet)+'</b></span>')+'</div>';""",
    """'<span><b>'+fmtHours(result.summary.workedMin || 0)+'</b> worked</span>'+
    (hideSal ? '' : '<span>Net <b>'+fmtMoney(result.summary.finalNet)+'</b></span>')+'</div>';""")

# ── 66. department-wise shifts (shiftScope.js): each shift lists the departments (and "Reporting managers")
#        it is for; a staff member whose department is listed somewhere sees and is planned only on those
#        shifts plus the open ones. Shift Master gets a Departments column; the planner legend and the
#        .xlsx drop-down show only shifts usable by the staff in view. ──
rep("""function shiftAllowedFor(shift, emp){
  const ad = shift && shift.allowedDesignations;
  if(!ad || !ad.length) return true;
  if(!emp) return false;
  if(ad.includes(emp.designation)) return true;
  if(ad.includes('ADMIN') && (emp.role==='admin' || emp.role==='super_admin')) return true;
  return false;
}""", """function shiftAllowedFor(shift, emp){ return shiftAllowed(shift, emp, SHIFT_MASTER); }
/* the shifts usable by at least one of the staff a planner is looking at */
function plannerShifts(){ const list = shiftsForStaff(activeOnly(SHIFT_MASTER), plannerStaff()); return list.length ? list : activeOnly(SHIFT_MASTER); }""")
rep("""    activeOnly(SHIFT_MASTER).map(sm=>'<span class="planner-cell '+plannerClass(sm.code)+'" style="pointer-events:none;">'+sm.letter+'</span> '+sm.name+' &nbsp;').join('')+""",
    """    plannerShifts().map(sm=>'<span class="planner-cell '+plannerClass(sm.code)+'" style="pointer-events:none;">'+sm.letter+'</span> '+sm.name+' &nbsp;').join('')+""")
rep("""{choices: planChoices(activeOnly(SHIFT_MASTER)), editManager""", """{choices: planChoices(plannerShifts()), editManager""")
rep("""<th>Allowed late (min)</th><th>Allowed extra-late (min)</th><th>Times / salary month</th><th></th>""",
    """<th>Allowed late (min)</th><th>Allowed extra-late (min)</th><th>Times / salary month</th><th>Departments</th><th></th>""")
rep("""      '<td><input class="editable mono" data-field="extraLateMaxPerMonth" type="number" min="0" value="'+s.extraLateMaxPerMonth+'" style="width:56px;"></td>'+""",
    """      '<td><input class="editable mono" data-field="extraLateMaxPerMonth" type="number" min="0" value="'+s.extraLateMaxPerMonth+'" style="width:56px;"></td>'+
      '<td><button class="iconbtn" data-shift-depts="'+s.code+'" style="max-width:220px;white-space:normal;text-align:left;">'+escapeHTML(departmentsLabel(s, DEPARTMENTS))+'</button></td>'+""")
rep("""the planner simply skips them for everyone else.</div>';""",
    """the planner simply skips them for everyone else. Departments: a shift set to some departments (or Reporting managers) is offered only to them; a department named on any shift sees only its own shifts plus those open to all departments, and a department named on none still sees every shift. Reporting managers in the Shift Planner see only the shifts their staff can use.</div>';""")
rep("""  body.querySelectorAll('[data-susp-shift]').forEach(btn=>{""", """  body.querySelectorAll('[data-shift-depts]').forEach(btn=>{
    btn.onclick = ()=> openShiftDepartments(shiftByCode(btn.dataset.shiftDepts));
  });
  body.querySelectorAll('[data-susp-shift]').forEach(btn=>{""")
rep("""/* ---- Shift Master ---- */
function renderShiftMaster(){""", """/* ---- Shift Master ---- */
function openShiftDepartments(s){
  if(!s) return;
  const modalRoot = document.getElementById('modalRoot');
  const cur = s.allowedDepartments || [];
  const box = (code, label)=> '<label style="display:flex;gap:8px;align-items:center;padding:4px 0;font-weight:500;"><input type="checkbox" class="sd-dept" value="'+escapeAttr(code)+'"'+(cur.includes(code)?' checked':'')+'> '+escapeHTML(label)+'</label>';
  modalRoot.innerHTML = ''+
  '<div class="modal-back" id="modalBack"><div class="modal narrow">'+
    '<div class="modal-head"><h3 style="font-size:15px;">Departments — '+escapeHTML(s.letter+' · '+s.name)+'</h3><button class="closebtn" id="modalClose">✕</button></div>'+
    '<div class="modal-body">'+
      '<div class="hint" style="margin-bottom:8px;">Tick the departments this shift is for. Leave all unticked to offer it to every department.</div>'+
      box(MANAGERS, 'Reporting managers (role Manager)')+
      activeOnly(DEPARTMENTS, null).map(d=>box(d.code, d.name)).join('')+
      '<button class="btn" style="width:100%;margin-top:10px;" id="sdSave">Save</button>'+
    '</div>'+
  '</div></div>';
  document.getElementById('modalClose').onclick = ()=> modalRoot.innerHTML='';
  document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') modalRoot.innerHTML=''; });
  document.getElementById('sdSave').onclick = ()=>{
    const picked = [...modalRoot.querySelectorAll('.sd-dept:checked')].map(c=>c.value);
    s.allowedDepartments = picked.length ? picked : null;
    modalRoot.innerHTML = '';
    renderShiftMaster();
  };
}
function renderShiftMaster(){""")

# ── 67. late arrivals and double shifts (lateRule.js): every 3rd late day in the cycle (beyond grace and the
#        extra-late allowance, not covered by approved permission) = ½ day loss of pay, no per-minute
#        deduction (Payroll Settings: lateLopEvery / lateLopDays). Shift Master "Counts as days" (payDays):
#        a planned double shift counts as two days' attendance and pays the extra day; double shifts are
#        never guessed from punch times. ──
def _d(x): return '\n'.join(l[2:] if l.startswith('  ') else l for l in x.split('\n'))
def rep2(a, b, n=1): rep(_d(a), _d(b), n)
rep2("""    const pool = activeOnly(SHIFT_MASTER).length ? activeOnly(SHIFT_MASTER) : SHIFT_MASTER;
    let best=pool[0], bd=Infinity;
    for(const s of pool){ const d=Math.abs(inMin-shiftStartMin(s)); if(d<bd){ bd=d; best=s; } }""",
"""    const single = activeOnly(SHIFT_MASTER).filter(s=>!extraDaysFor(s));
    const pool = single.length ? single : (activeOnly(SHIFT_MASTER).length ? activeOnly(SHIFT_MASTER) : SHIFT_MASTER);
    let best=pool[0], bd=Infinity;
    for(const s of pool){ const d=Math.abs(inMin-shiftStartMin(s)); if(d<bd){ bd=d; best=s; } }""")
rep2("""    const pool = activeOnly(SHIFT_MASTER).filter(s=>!isGeneralShift(s) && shiftAllowedFor(s, emp));""",
     """    const pool = activeOnly(SHIFT_MASTER).filter(s=>!isGeneralShift(s) && !extraDaysFor(s) && shiftAllowedFor(s, emp));""")
rep2("""    const extraLateUsed = {}; // per shift code, this cycle""",
     """    const extraLateUsed = {}; // per shift code, this cycle
    const lateRuleNow = lateRule(PAYROLL_SETTINGS);
    let lateCount = 0, lateLop = 0, extraDays = 0;""")
rep2("""          if(uncovered > 0){
            const ded = uncovered * perMinute;
            row.deduction += ded;
            totalDeduction += ded;
            row.note = fromPerm>0
              ? late+'m late - '+fromPerm+'m covered by approved permission ('+fmtMin(approvedToday)+'), '+uncovered+'m deducted from pay'
              : late+'m late - '+(approvedToday ? 'permission balance used up' : 'no approved permission')+', '+uncovered+'m deducted from pay';

            cumulativeUncovered += uncovered;
            while(cumulativeUncovered >= CONSOLIDATED_LEAVE_MIN){
              cumulativeUncovered -= CONSOLIDATED_LEAVE_MIN;
              if(clRemaining>0){
                clRemaining--;
                row.deduction -= perDay;
                totalDeduction -= perDay;
                row.note += ' · 8h consolidated lateness offset using CL';
              } else {
                row.note += ' · 8h consolidated lateness = 1 day loss of pay';
              }
            }
          } else {""",
"""          if(uncovered > 0){
            const step = addLateDay(lateCount, lateRuleNow);
            lateCount = step.count;
            row.lateCount = step.count;
            if(step.lopDays > 0){
              const ded = perDay * step.lopDays;
              row.deduction += ded;
              totalDeduction += ded;
              lateLop += step.lopDays;
            }
            row.note = (fromPerm>0
              ? late+'m late - '+fromPerm+'m covered by approved permission ('+fmtMin(approvedToday)+'), still late'
              : late+'m late - '+(approvedToday ? 'permission balance used up' : 'no approved permission'))+' · '+lateDayNote(step, lateRuleNow);
          } else {""")
rep2("""        // Overtime: minutes worked past shift end, for OT-eligible staff on non-overnight shifts.""",
     """        const xd = extraDaysFor(shift);
        if(xd > 0){
          row.extraDays = xd; extraDays += xd;
          row.note += ' · double shift ('+shift.name+'): counts as '+fmtDays(1+xd)+' days, '+fmtDays(xd)+' extra day paid';
        }

        // Overtime: minutes worked past shift end, for OT-eligible staff on non-overnight shifts.""")
rep2("""    const pdSum = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);
    const summary = {""", """    const pdSum = permissionDisplay(monthlyPermissionMin, permissionPool - permissionRemaining);
    const extraDayPay = extraDays * perDay;
    const summary = {""")
rep2("""      finalNet: grossPay - totalDeduction - statutoryDeduction + otPay,
      presentDays: rows.filter(r=>r.status==='P').length,""",
"""      finalNet: grossPay - totalDeduction - statutoryDeduction + otPay + extraDayPay,
      presentDays: rows.filter(r=>r.status==='P').length + extraDays,
      extraDays, extraDayPay, lateCount, lateLopDays: lateLop,""")
rep2("""      stat('Late instances', summary.lateDays)+""",
     """      stat('Late instances', summary.lateDays + (summary.lateLopDays ? ' · '+fmtDays(summary.lateLopDays)+' day LOP' : ''), summary.lateLopDays ? 'rose' : '')+
      (summary.extraDays ? stat('Double-shift days', '+'+fmtDays(summary.extraDays), 'teal') : '')+""")
rep2("""      stat('Overtime pay', fmtMoney(summary.otPay), summary.otPay>0.5?'teal':'')+
      stat('Net payable', fmtMoney(summary.finalNet), 'teal'))+""",
"""      stat('Overtime pay', fmtMoney(summary.otPay), summary.otPay>0.5?'teal':'')+
      (summary.extraDayPay>0.5 ? stat('Extra shift pay', fmtMoney(summary.extraDayPay), 'teal') : '')+
      stat('Net payable', fmtMoney(summary.finalNet), 'teal'))+""")
rep2("""          (s.otPay>0.5?'<div class="payslip-row"><span>Overtime pay ('+fmtMin(s.otMinutesTotal)+')</span><span class="mono">+'+fmtMoney(s.otPay)+'</span></div>':'')+""",
"""          (s.otPay>0.5?'<div class="payslip-row"><span>Overtime pay ('+fmtMin(s.otMinutesTotal)+')</span><span class="mono">+'+fmtMoney(s.otPay)+'</span></div>':'')+
          (s.extraDayPay>0.5?'<div class="payslip-row"><span>Extra shift pay ('+fmtDays(s.extraDays)+' day'+(s.extraDays>1?'s':'')+')</span><span class="mono">+'+fmtMoney(s.extraDayPay)+'</span></div>':'')+""")
# Payroll Settings
rep2("""    '<div class="hint">Usage over the allowance (e.g. 2h 7m) is counted as the round-up hours with no deduction; minutes beyond that are deducted per minute.</div>'+""",
"""    '<div class="hint">Usage over the allowance (e.g. 2h 7m) is counted as the round-up hours with no deduction; lateness beyond that makes the day a late day.</div>'+
    '<div class="section-title">Late arrivals</div>'+
    '<div class="form-row"><label>Loss of pay after every … late days</label><input id="psLateEvery" type="number" min="1" step="1" value="'+lateRule(p).every+'"></div>'+
    '<div class="form-row"><label>Loss of pay each time (days)</label><input id="psLateDays" type="number" min="0" step="0.5" value="'+lateRule(p).lopDays+'"></div>'+
    '<div class="hint">A late day = late beyond the shift\\'s grace and its monthly extra-late allowance, and not covered by an approved permission. Minutes are not deducted: every '+lateRule(p).every+' late days in a pay cycle cost '+fmtDays(lateRule(p).lopDays)+' day of pay.</div>'+""")
rep2("""      p.permissionRoundUpToHours = parseFloat(document.getElementById('psPermRound').value) || 0;""",
     """      p.permissionRoundUpToHours = parseFloat(document.getElementById('psPermRound').value) || 0;
      p.lateLopEvery = Math.max(1, parseInt(document.getElementById('psLateEvery').value) || 3);
      { const v = parseFloat(document.getElementById('psLateDays').value); p.lateLopDays = v >= 0 ? v : 0.5; }""")
# Shift Master: Counts as days
rep2("""<th>Times / salary month</th><th>Departments</th>""", """<th>Times / salary month</th><th>Counts as days</th><th>Departments</th>""")
rep2("""      '<td><button class="iconbtn" data-shift-depts=""",
     """      '<td><input class="editable mono" data-field="payDays" type="number" min="1" max="3" step="1" value="'+(s.payDays||1)+'" style="width:48px;" title="2 = a double shift (e.g. MS + AS): two days\\' attendance, the extra day paid"></td>'+
      '<td><button class="iconbtn" data-shift-depts=""")
rep2("""        const numeric = ['allowedLateMin','allowedExtraLateMin','extraLateMaxPerMonth'].includes(field);
        s[field] = numeric ? (parseInt(inp.value)||0) : inp.value;""",
"""        const numeric = ['allowedLateMin','allowedExtraLateMin','extraLateMaxPerMonth'].includes(field);
        s[field] = field==='payDays' ? Math.max(1, parseInt(inp.value)||1) : numeric ? (parseInt(inp.value)||0) : inp.value;""")
rep2("""        {id:'extraLateMaxPerMonth', label:'Times / salary month', type:'number', value:3},
      ], (v)=>{""", """        {id:'extraLateMaxPerMonth', label:'Times / salary month', type:'number', value:3},
        {id:'payDays', label:'Counts as days (2 = double shift)', type:'number', value:1},
      ], (v)=>{""")
rep2("""          extraLateMaxPerMonth: parseInt(v.extraLateMaxPerMonth)||0,
        });""", """          extraLateMaxPerMonth: parseInt(v.extraLateMaxPerMonth)||0,
          payDays: Math.max(1, parseInt(v.payDays)||1),
        });""")
rep2("""(once used up, or once late exceeds grace + extra-late, the full late duration is charged against the permission pool and then pay, exactly as on the Shift Ledger).""",
     """(once used up, or once late exceeds grace + extra-late, an approved permission can cover it; otherwise it is a late day — every few late days cost part of a day\\'s pay, set in Payroll Settings). Counts as days = 2 makes a double shift (e.g. MS + AS 08:00–20:00, AS + NS 13:00–08:00, NS + MS 20:00–15:00): planned on the Shift Planner it counts as two days\\' attendance and the extra day is paid; lateness is counted from its start. Double shifts are only used where planned, never guessed from punch times.""")

# ── 68. the PDF library (jsPDF + autotable, ~0.4 MB) loads the first time a payslip PDF is made, not with the app,
#        so phones download much less before the first screen. ──
rep("""async function payslipPDF(d){
  const s = d.slip, e = d.emp;""", """async function payslipPDF(d){
  const [{ jsPDF }, { default: autoTable }] = await Promise.all([import('jspdf'), import('jspdf-autotable')]);
  const s = d.slip, e = d.emp;""")

# ── 69. files attached to a bell notification (hr_notifications.files / file_data, migration 0035): listed on the
#        card with a Download button; the contents are fetched only when downloaded (or from files[i].url, a
#        same-site path of a file shipped in public/). ──
rep("""    (n.steps && n.steps.length ? '<div class="section-title" style="margin:6px 0 2px;">How to fix</div><ol class="notif-steps">'+n.steps.map(st=>'<li>'+escapeHTML(st)+'</li>').join('')+'</ol>' : '')+
    '<div class="notif-actions">'+""", """    (n.steps && n.steps.length ? '<div class="section-title" style="margin:6px 0 2px;">How to fix</div><ol class="notif-steps">'+n.steps.map(st=>'<li>'+escapeHTML(st)+'</li>').join('')+'</ol>' : '')+
    (n.files && n.files.length ? '<div class="section-title" style="margin:6px 0 2px;">Files</div><div style="display:flex;flex-direction:column;gap:6px;margin-bottom:6px;">'+
      n.files.map((f,i)=>'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">&#128206; <span>'+escapeHTML(f.name||('File '+(i+1)))+'</span>'+
        (f.size ? '<span class="hint" style="margin:0;">'+Math.max(1, Math.round(f.size/1024))+' KB</span>' : '')+
        '<button class="btn sm" data-notif-file="'+n.id+':'+i+'">Download</button></div>').join('')+'</div>' : '')+
    '<div class="notif-actions">'+""")
rep("""    modalRoot.querySelectorAll('[data-notif-done]').forEach(b=> b.onclick = ()=> mark(b.dataset.notifDone, true));""",
    """    modalRoot.querySelectorAll('[data-notif-file]').forEach(b=> b.onclick = async ()=>{
      const [id, idx] = b.dataset.notifFile.split(':').map(Number);
      const n = NOTIFS.find(x=>x.id===id); const f = n && n.files && n.files[idx];
      if(!f) return;
      b.disabled = true; const label = b.textContent; b.textContent = 'Downloading…';
      try{
        let bytes;
        if(f.url){
          // a file shipped with the app (public/…): only same-site paths
          if(!/^\/[A-Za-z0-9._\/-]+$/.test(f.url)) throw new Error('Unsupported file link');
          const res = await fetch(f.url, {cache: 'no-store'});
          if(!res.ok) throw new Error('File not available yet ('+res.status+')');
          bytes = new Uint8Array(await res.arrayBuffer());
        } else {
          const b64 = await env.notificationFile(id, idx);
          const bin = atob(b64); bytes = new Uint8Array(bin.length);
          for(let i=0;i<bin.length;i++) bytes[i] = bin.charCodeAt(i);
        }
        saveBytes(f.name || 'file', bytes, f.type || 'application/octet-stream');
      }catch(e){ alert('Could not download: '+(e && e.message ? e.message : e)); }
      b.disabled = false; b.textContent = label;
    });
    modalRoot.querySelectorAll('[data-notif-done]').forEach(b=> b.onclick = ()=> mark(b.dataset.notifDone, true));""")

# ── 70. permission: an approved permission counts in full against the monthly hours (coming late or leaving
#        early); it covers lateness, and what is left after it gets the shift's grace before it is a late day. ──
rep2("""        extraLateUsed[shift.code] = extraLateUsed[shift.code] || 0;

        if(late === 0){""", """        extraLateUsed[shift.code] = extraLateUsed[shift.code] || 0;
        const approvedToday = approvedPermMin[rec.date] || 0;
        const permToday = approvedToday ? Math.min(approvedToday, permissionRemaining) : 0;
        if(permToday){ permissionRemaining -= permToday; row.permUsed = permToday; }

        if(late === 0){""")
rep2("""          const approvedToday = approvedPermMin[rec.date] || 0;
          const fromPerm = permissionCover(late, approvedToday, permissionRemaining);
          permissionRemaining -= fromPerm;
          row.permUsed = fromPerm;
          const uncovered = late - fromPerm;

          if(uncovered > 0){""", """          const fromPerm = Math.min(late, permToday);
          const uncovered = late - fromPerm;

          if(uncovered > (fromPerm > 0 ? grace : 0)){""")
rep2("""          } else {
            row.note = late+'m late - covered by approved permission ('+fmtMin(approvedToday)+')';
          }
        }
""", """          } else {
            row.note = late+'m late - covered by approved permission ('+fmtMin(approvedToday)+')';
          }
        }
        if(permToday && !/permission/.test(row.note)) row.note += ' · approved permission '+fmtMin(permToday)+' counted';
""")

# ── 71. a unit's device file does not mark staff of another unit absent (no punch, not multi-unit) —
#        skipOtherUnitBlank (multiUnit.js). ──
rep2("""  async function commitAttendanceImport(records){
    let added=0, updated=0;""", """  async function commitAttendanceImport(records){
    let added=0, updated=0;
    {
      const unitOfFile = fileUnit(records.map(r=>r.empNo), new Map(STAFF.map(s=>[s.empNo, s]))).unit;
      const kept = records.filter(r=> !skipOtherUnitBlank(r, findStaff(r.empNo), unitOfFile));
      if(kept.length && kept.length < records.length) records = kept;
    }""")

# ── 72. (28 Nov list) "Hours worked" is not a separate box on the staff overview / phone summary — the Hours column
#        and each day's hours are enough; the OT column is not shown in the attendance table (OT pay unchanged). ──
rep2("""      stat('Hours worked', fmtHours(summary.workedMin || 0))+
""", "")
rep2("""      '<span><b>'+fmtHours(result.summary.workedMin || 0)+'</b> worked</span>'+
""", "")
rep2("""        '<td class="mono">'+ot+'</td>'+
        (hideSal ? '' :""", """        (hideSal ? '' :""")
rep2("""<th>Hours</th><th>Late</th><th>Permission</th><th>OT</th>'+(hideSal""", """<th>Hours</th><th>Late</th><th>Permission</th>'+(hideSal""")

# ── 73. alternative employee: colleagues of the same department first (same unit), a search box, and
#        "All departments" when nobody in the department can cover. ──
rep2("""        '<div class="form-row"><label>Alternative employee covering your work (required, same unit)</label><select id="lvAlt">'+
          '<option value="">Select a colleague…</option>'+
          (sameUnitStaff.length ? sameUnitStaff.map(s=>'<option value="'+s.empNo+'">'+s.name+' ('+s.empNo+')</option>').join('') : '')+
        '</select></div>'+""", """        '<div class="form-row"><label>Alternative employee covering your work (required, same unit)</label>'+
          '<input id="lvAltSearch" type="search" placeholder="Search name or Staff Code…" autocomplete="off" style="margin-bottom:6px;">'+
          '<select id="lvAltAll" style="margin-bottom:6px;"><option value="dept">Show: my department</option><option value="all">Show: all departments</option></select>'+
          '<select id="lvAlt"></select></div>'+""")
rep2("""    document.getElementById('lvType').onchange = (e)=> document.getElementById('lvHoursRow').style.display = e.target.value==='Permission' ? 'block' : 'none';""",
"""    document.getElementById('lvType').onchange = (e)=> document.getElementById('lvHoursRow').style.display = e.target.value==='Permission' ? 'block' : 'none';
    {
      const sameDept = sameUnitStaff.filter(s=> s.department && s.department===emp.department);
      const altAll = document.getElementById('lvAltAll');
      if(!sameDept.length) altAll.value = 'all';
      const drawAlt = ()=>{
        const sel = document.getElementById('lvAlt'), cur = sel.value;
        const q = document.getElementById('lvAltSearch').value.trim().toLowerCase();
        const pool = (altAll.value==='all' ? sameUnitStaff : sameDept).filter(s=> !q || String(s.name).toLowerCase().includes(q) || String(s.empNo).includes(q))
          .slice().sort((a,b)=> String(a.name).localeCompare(String(b.name)));
        sel.innerHTML = '<option value="">'+(pool.length ? 'Select a colleague… ('+pool.length+')' : 'No match — try another name or show all departments')+'</option>'+
          pool.map(s=>'<option value="'+escapeAttr(s.empNo)+'"'+(s.empNo===cur?' selected':'')+'>'+escapeHTML(s.name)+' ('+escapeHTML(s.empNo)+')'+(altAll.value==='all' && s.department!==emp.department ? ' · '+escapeHTML(deptName(s.department)) : '')+'</option>').join('');
        if(pool.length===1) sel.value = pool[0].empNo;
      };
      document.getElementById('lvAltSearch').oninput = drawAlt;
      altAll.onchange = drawAlt;
      drawAlt();
    }""")

# ── 74. half-day leave (General Shift staff: type HD, first / second half — ½ CL, lateness from mid-shift for the
#        first half) and comp-off leave (type CO: the day becomes 'CO', paid, CL not used; uses comp-off days
#        from hr_comp_off). Rules: leaveExtras.js. ──
rep2("""  let TASK_TEMPLATES = env.data.TASK_TEMPLATES;""", """  let TASK_TEMPLATES = env.data.TASK_TEMPLATES;
  const COMP_OFF = env.data.COMP_OFF || [];
  /* comp-off days available to a staff member today (oldest credit first; pending requests hold a day) */
  function compOffFor(empNo){
    return compOffBalance(COMP_OFF.filter(c=>c.empNo===empNo), LEAVES.filter(l=>l.empNo===empNo && l.type===COMP_OFF_TYPE), todayISO());
  }""")
rep2("""  function leaveTypeLabel(t){ return t===APPROVED_LEAVE ? 'Approved leave' : t===MANAGER_WO ? 'Week off' : t; }""",
     """  function leaveTypeLabel(t, l){ return t===APPROVED_LEAVE ? 'Approved leave' : t===MANAGER_WO ? 'Week off' : t===HALF_DAY ? 'Half-day leave'+(l && l.half ? ' ('+halfLabel(l.half)+')' : '') : t===COMP_OFF_TYPE ? 'Comp-off' : t; }""")
rep("leaveTypeLabel(l.type)", "leaveTypeLabel(l.type, l)", 8)
rep2("""    const label = {P:'Present', CL:'CL', AL:'Approved leave', A:'Absent',""", """    const label = {P:'Present', CL:'CL', AL:'Approved leave', CO:'Comp-off', A:'Absent',""")
# computeCycle
rep2("""    const extraLateUsed = {}; // per shift code, this cycle""", """    const extraLateUsed = {}; // per shift code, this cycle
    const halfDays = {}; // approved half-day leave: date → 'first' | 'second'
    LEAVES.forEach(l=>{ if(l.empNo===empNo && l.type===HALF_DAY && l.status==='Approved') halfDays[l.date] = l.half || 'second'; });
    const doubleAsCompOff = new Set(COMP_OFF.filter(c=>c.empNo===empNo && c.kind==='double').map(c=>c.earnedOn));
    const holidayCompOff = new Set(COMP_OFF.filter(c=>c.empNo===empNo && c.kind==='holiday').map(c=>c.earnedOn));""")
rep2("""      if(isHoliday(rec.date)){
        row.status = 'H';
        row.note = 'Declared holiday - no impact regardless of punch';""", """      if(isHoliday(rec.date)){
        row.status = 'H';
        row.note = 'Declared holiday - no impact regardless of punch';
        if(rec.in || rec.out){ row.holidayWorked = true; row.note += ' · worked on the holiday'+(holidayCompOff.has(rec.date) ? ' — comp-off given' : ' — comp-off can be given'); }""")
rep2("""      } else if(rec.status==='AL'){""", """      } else if(rec.status==='CO'){
        row.note='Comp-off - paid, CL not used';
      } else if(rec.status==='AL'){""")
rep2("""        if(clRemaining>0){ clRemaining--; row.note='Unplanned absence - auto-covered by CL'; }
        else { row.deduction=perDay; totalDeduction+=perDay; row.note='Unplanned absence - loss of pay'; }""",
"""        if(clRemaining>=1){ clRemaining--; row.note='Unplanned absence - auto-covered by CL'; }
        else if(clRemaining>0){ clRemaining=0; row.deduction=perDay/2; totalDeduction+=perDay/2; row.note='Unplanned absence - ½ CL left used, ½ day loss of pay'; }
        else { row.deduction=perDay; totalDeduction+=perDay; row.note='Unplanned absence - loss of pay'; }
        if(halfDays[rec.date]) row.note += ' (half-day leave was approved, but there is no punch)';""")
rep2("""        if(clRemaining>0){ clRemaining--; row.note='Casual leave (paid)'; }""",
     """        if(clRemaining>=1){ clRemaining--; row.note='Casual leave (paid)'; }""")
rep2("""        const shift = effectiveShift(empNo, rec.date, inMin);""", """        // a half-day leave keeps the Staff Master (General) shift — a mid-day IN must not pick another shift
        const hdOwn = halfDays[rec.date] ? shiftByCode((findStaff(empNo) || {}).shiftCode) : null;
        const shift = (hdOwn && !shiftByCode(ROSTER[rosterKey(empNo, rec.date)])) ? hdOwn : effectiveShift(empNo, rec.date, inMin);""")
rep2("""        const late = Math.max(0, inMin - shiftStartMin(shift));""", """        const hd = halfDays[rec.date];
        const late = Math.max(0, inMin - (hd ? halfDayStartMin(shift, hd) : shiftStartMin(shift)));""")
rep2("""        const xd = extraDaysFor(shift);
        if(xd > 0){""", """        if(hd){
          row.halfDay = hd;
          if(clRemaining>=0.5){ clRemaining-=0.5; row.note += ' · half-day leave ('+halfLabel(hd)+') — ½ CL'; }
          else { row.deduction += perDay/2; totalDeduction += perDay/2; row.note += ' · half-day leave ('+halfLabel(hd)+') — no CL left, ½ day loss of pay'; }
        }
        const xd = doubleAsCompOff.has(rec.date) ? 0 : extraDaysFor(shift);
        if(extraDaysFor(shift) > 0 && !xd) row.note += ' · double shift ('+shift.name+') taken as comp-off — no extra pay';
        if(xd > 0){""")
rep2("""      alDays: rows.filter(r=>r.status==='AL').length,""", """      alDays: rows.filter(r=>r.status==='AL').length,
      coDays: rows.filter(r=>r.status==='CO').length,
      halfDays: rows.filter(r=>r.halfDay).length,""")
# approve / apply to attendance / withdraw
rep2("""      if(l.type==='CL'){
        // keep the day as it is now, so a later withdrawal can put it back""", """      if(l.type==='CL' || l.type===COMP_OFF_TYPE){
        // keep the day as it is now, so a later withdrawal can put it back""")
rep2("""    if(l.type!=='CL' && l.type!==APPROVED_LEAVE) return;""", """    if(l.type!=='CL' && l.type!==APPROVED_LEAVE && l.type!==COMP_OFF_TYPE) return;""")
rep2("""    const what = l.type===MANAGER_WO ? 'Week off' : l.type===APPROVED_LEAVE ? 'Approved leave' : l.type==='CL' ? 'Casual Leave' : 'Permission'+(l.hours ? ' ('+l.hours+'h)' : '');""",
     """    const what = l.type==='CL' ? 'Casual Leave' : leaveTypeLabel(l.type, l)+(l.type==='Permission' && l.hours ? ' ('+l.hours+'h)' : '');""")
rep2("""    const effect = l.type===MANAGER_WO ?""", """    const effect = l.type===HALF_DAY ? 'The day counts as a full working day again (no ½ CL); lateness is counted from the shift start.'
      : l.type===COMP_OFF_TYPE ? 'That day goes back to how it was before the comp-off was approved, and the comp-off day is free again.'
      : l.type===MANAGER_WO ?""")
rep2("""    if(l.type==='CL' || l.type===APPROVED_LEAVE){
      let current = (ATTENDANCE[l.empNo] || {records:[]}).records.find(r=>r.date===l.date) || null;""", """    if(l.type==='CL' || l.type===APPROVED_LEAVE || l.type===COMP_OFF_TYPE){
      let current = (ATTENDANCE[l.empNo] || {records:[]}).records.find(r=>r.date===l.date) || null;""")
# apply form
rep2("""      '<div class="modal-head"><h3 style="font-size:15px;">Apply for CL / Permission</h3><button class="closebtn" id="modalClose">✕</button></div>'+
      '<div class="modal-body">'+
        '<div class="form-row"><label>Type</label><select id="lvType"><option value="CL">Casual Leave</option><option value="Permission">Permission (hours)</option></select></div>'+
        '<div class="form-row" id="lvHoursRow" style="display:none;"><label>Hours</label><input id="lvHours" type="number" min="1" max="4" value="2"></div>'+""",
"""      '<div class="modal-head"><h3 style="font-size:15px;">Apply for leave / permission</h3><button class="closebtn" id="modalClose">✕</button></div>'+
      '<div class="modal-body">'+
        '<div class="form-row"><label>Type</label><select id="lvType"><option value="CL">Casual Leave</option><option value="Permission">Permission (hours)</option>'+
          (canHalf ? '<option value="'+HALF_DAY+'">Half-day leave</option>' : '')+
          (coBal.available>=1 ? '<option value="'+COMP_OFF_TYPE+'">Comp-off ('+fmtDays(coBal.available)+' day'+(coBal.available===1?'':'s')+' available)</option>' : '')+
        '</select></div>'+
        '<div class="form-row" id="lvHoursRow" style="display:none;"><label>Hours</label><input id="lvHours" type="number" min="1" max="4" value="2"></div>'+
        '<div class="form-row" id="lvHalfRow" style="display:none;"><label>Which half</label><select id="lvHalf"><option value="first">First half (come in at mid-shift)</option><option value="second">Second half (leave at mid-shift)</option></select></div>'+""")
rep2("""    const sameUnitStaff = STAFF.filter(s=>s.unitCode===emp.unitCode && s.empNo!==empNo);""", """    const sameUnitStaff = STAFF.filter(s=>s.unitCode===emp.unitCode && s.empNo!==empNo);
    const canHalf = halfDayAllowed(shiftByCode(emp.shiftCode));
    const coBal = compOffFor(empNo);""")
rep2("""    document.getElementById('lvType').onchange = (e)=> document.getElementById('lvHoursRow').style.display = e.target.value==='Permission' ? 'block' : 'none';""",
     """    document.getElementById('lvType').onchange = (e)=>{
      document.getElementById('lvHoursRow').style.display = e.target.value==='Permission' ? 'block' : 'none';
      document.getElementById('lvHalfRow').style.display = e.target.value===HALF_DAY ? 'block' : 'none';
    };""")
rep2("""      if(type==='Permission') rec.hours = parseInt(document.getElementById('lvHours').value)||1;""", """      if(type==='Permission') rec.hours = parseInt(document.getElementById('lvHours').value)||1;
      if(type===HALF_DAY) rec.half = document.getElementById('lvHalf').value;
      if(type===COMP_OFF_TYPE){
        if(compOffFor(empNo).available < 1){ err.textContent = 'No comp-off day available.'; return; }
        const chk = compOffBalance(COMP_OFF.filter(c=>c.empNo===empNo), LEAVES.filter(l=>l.empNo===empNo && l.type===COMP_OFF_TYPE).concat([rec]), todayISO());
        if(chk.unmatched.includes(rec.id)){
          const firstDay = chk.credits.filter(c=>c.left>0 && c.expiresOn>=todayISO()).map(c=>c.earnedOn).sort()[0];
          err.textContent = 'Your comp-off day can be used from '+(firstDay ? fmtDate(firstDay) : 'the day it was earned')+' until it expires — choose a date in that range.';
          return;
        }
      }""")
# staff leave page
rep2("""          stat('Permission remaining', fmtMin(result.summary.permissionRemaining)+' / '+fmtMin(result.summary.monthlyPermissionMin), 'teal')+
        '</div>'+""", """          stat('Permission remaining', fmtMin(result.summary.permissionRemaining)+' / '+fmtMin(result.summary.monthlyPermissionMin), 'teal')+
          (()=>{ const b = compOffFor(currentStaff); return (b.available || COMP_OFF.some(c=>c.empNo===currentStaff)) ? stat('Comp-off available', fmtDays(b.available)+' day'+(b.available===1?'':'s'), 'teal') : ''; })()+
        '</div>'+
        (()=>{ const b = compOffFor(currentStaff); return b.expiringSoon.length ? '<div class="hint" style="margin:-4px 0 10px;">Comp-off expiring soon: '+b.expiringSoon.map(c=>fmtDays(c.left)+' day by '+fmtDate(c.expiresOn)).join(', ')+'.</div>' : ''; })()+""")
rep2("""<button class="btn sm" id="newLeaveBtn">+ Apply for CL / Permission</button>""", """<button class="btn sm" id="newLeaveBtn">+ Apply for leave / permission</button>""")

# ── 75. Comp-off dialog (Leave & Permission → Comp-off): days of this pay cycle that can earn comp-off (a planned
#        double shift — instead of its extra pay — or work on a declared holiday), a grant for anything else
#        (e.g. pending leave), and each person's comp-off days with expiry; unused days can be removed. ──
rep2("""      '<button class="btn sm" id="alAddBtn" title="Turn an absence of your staff into approved leave (paid, does not use CL) or a week off">+ Approved leave / week off for an absence</button>'+""",
     """      '<button class="btn sm" id="alAddBtn" title="Turn an absence of your staff into approved leave (paid, does not use CL) or a week off">+ Approved leave / week off for an absence</button>'+
      '<button class="btn sm" id="coBtn" title="Give comp-off for a double shift, work on a holiday or pending leave; see each person\\'s comp-off days">Comp-off</button>'+""")
rep2("""    document.getElementById('alAddBtn').onclick = ()=> openApprovedLeaveDialog(scopedIds);""",
     """    document.getElementById('alAddBtn').onclick = ()=> openApprovedLeaveDialog(scopedIds);
    document.getElementById('coBtn').onclick = ()=> openCompOffDialog(scopedIds);""")
rep2("""  function applyApprovedLeaveToAttendance(l){""", """  /* "Tue, 01 Dec 2026" — phones show a date box in the phone's own order (12/01/2026 = 1 Dec on US-English phones) */
  function fmtDateLong(iso){ return new Date(iso+'T00:00:00').toLocaleDateString('en-IN', {weekday:'short', day:'2-digit', month:'short', year:'numeric'}); }
  function openCompOffDialog(scopedIds){
    const modalRoot = document.getElementById('modalRoot');
    const people = [...scopedIds].map(id=>findStaff(id)).filter(Boolean).sort((a,b)=>String(a.name).localeCompare(String(b.name)));
    const by = currentAdminAccount ? currentAdminAccount.name : '';
    const kindLabel = {double:'Double shift', holiday:'Worked on a holiday', grant:'Given by HR'};
    const draw = (msg, isErr)=>{
      const cand = [];
      people.forEach(s=>{
        const r = computeCycle(s.empNo);
        if(!r || r.frozen) return;
        r.rows.forEach(row=>{
          const given = COMP_OFF.some(c=>c.empNo===s.empNo && c.earnedOn===row.date && c.kind!=='grant');
          if(given) return;
          if(row.extraDays>0) cand.push({s, date: row.date, kind:'double', what:'Double shift'+(row.shift ? ' ('+row.shift.name+')' : '')+' — comp-off instead of the extra day\\'s pay'});
          else if(row.holidayWorked) cand.push({s, date: row.date, kind:'holiday', what:'Worked on a holiday'});
        });
      });
      const withDays = people.filter(s=> COMP_OFF.some(c=>c.empNo===s.empNo) || LEAVES.some(l=>l.empNo===s.empNo && l.type===COMP_OFF_TYPE));
      modalRoot.innerHTML = ''+
      '<div class="modal-back" id="modalBack"><div class="modal" style="max-width:820px;">'+
        '<div class="modal-head"><h3 style="font-size:15px;">Comp-off</h3><button class="closebtn" id="modalClose">✕</button></div>'+
        '<div class="modal-body">'+
          (msg ? '<div class="'+(isErr?'error-text':'ns-bulk-panel')+'" style="margin-bottom:10px;">'+escapeHTML(msg)+'</div>' : '')+
          '<div class="hint" style="margin-bottom:10px;">A comp-off day is valid for '+COMP_OFF_VALID+' days. Staff use it with Apply → Comp-off; the day is paid and does not use CL. A double shift given as comp-off is not paid as an extra day.</div>'+
          '<div class="section-title">Can earn comp-off this pay cycle ('+cand.length+')</div>'+
          (cand.length ? '<div class="tbl-scroll" style="max-height:240px;"><table class="narrow"><thead><tr><th>Staff</th><th>Date</th><th>Why</th><th></th></tr></thead><tbody>'+
            cand.map((c,i)=>'<tr><td>'+escapeHTML(c.s.name)+' <span class="mono hint" style="margin:0;">'+escapeHTML(c.s.empNo)+'</span></td><td class="mono">'+fmtDate(c.date)+'</td><td>'+escapeHTML(c.what)+'</td>'+
              '<td><button class="btn sm" data-co-give="'+i+'">Give comp-off</button></td></tr>').join('')+'</tbody></table></div>'
            : '<div class="note">No planned double shifts or holiday work without comp-off in this pay cycle.</div>')+
          '<div class="section-title" style="margin-top:14px;">Give comp-off (e.g. pending leave)</div>'+
          '<div class="form-grid">'+
            '<div class="form-row"><label>Staff</label><select id="coStaff"><option value="">Select…</option>'+people.map(s=>'<option value="'+escapeAttr(s.empNo)+'">'+escapeHTML(s.name)+' ('+escapeHTML(s.empNo)+')</option>').join('')+'</select></div>'+
            '<div class="form-row"><label>Days</label><select id="coDays"><option value="1">1</option><option value="0.5">½</option><option value="2">2</option><option value="3">3</option></select></div>'+
            '<div class="form-row"><label>Earned on <span class="hint" id="coDateWords" style="margin:0;font-weight:600;"></span></label><input id="coDate" type="date" value="'+todayISO()+'" min="'+addDaysISO(todayISO(), -COMP_OFF_VALID)+'" max="'+addDaysISO(todayISO(), 62)+'"></div>'+
            '<div class="form-row"><label>Reason</label><input id="coReason" value="Pending leave"></div>'+
          '</div>'+
          '<button class="btn sm" id="coGrant">Give comp-off</button>'+
          '<div class="section-title" style="margin-top:14px;">Comp-off days</div>'+
          (withDays.length ? '<div class="tbl-scroll" style="max-height:260px;"><table class="narrow"><thead><tr><th>Staff</th><th>Available</th><th>Earned</th><th>Why</th><th>Days</th><th>Left</th><th>Expires</th><th></th></tr></thead><tbody>'+
            withDays.map(s=>{
              const b = compOffFor(s.empNo);
              const cs = b.credits.length ? b.credits : [null];
              return cs.map((c,j)=>'<tr>'+
                (j===0 ? '<td rowspan="'+cs.length+'">'+escapeHTML(s.name)+'</td><td rowspan="'+cs.length+'" class="mono"><b>'+fmtDays(b.available)+'</b>'+(b.unmatched.length ? ' <span class="late-flag">'+b.unmatched.length+' request(s) without a day</span>' : '')+'</td>' : '')+
                (c ? '<td class="mono">'+fmtDate(c.earnedOn)+'</td><td>'+escapeHTML(kindLabel[c.kind]||c.kind)+(c.reason && c.reason!==kindLabel[c.kind] ? ' <span class="hint" style="margin:0;">'+escapeHTML(c.reason)+'</span>' : '')+'</td>'+
                  '<td class="mono">'+fmtDays(c.days)+'</td><td class="mono">'+fmtDays(c.left)+'</td><td class="mono'+(c.expiresOn<todayISO()?' late-flag':'')+'">'+fmtDate(c.expiresOn)+'</td>'+
                  '<td>'+(c.left===c.days ? '<button class="iconbtn danger" data-co-remove="'+c.id+'">Remove</button>' : '')+'</td>'
                : '<td colspan="6" class="note">No comp-off days.</td>')+
              '</tr>').join('');
            }).join('')+'</tbody></table></div>' : '<div class="note">No comp-off days yet.</div>')+
        '</div>'+
      '</div></div>';
      const close = ()=>{ modalRoot.innerHTML=''; renderAdminLeave(); };
      document.getElementById('modalClose').onclick = close;
      document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') close(); });
      const save = async (rec, btn)=>{
        if(btn) btn.disabled = true;
        try{ await env.addCompOff(Object.assign({createdBy: by, expiresOn: compOffExpiry(rec.earnedOn)}, rec)); draw('Comp-off given: '+fmtDays(rec.days)+' day for '+(findStaff(rec.empNo)||{}).name+'.'); }
        catch(e){ draw('Could not save: '+((e && e.message) || e), true); }
      };
      { const di = document.getElementById('coDate'), dw = document.getElementById('coDateWords');
        const paint = ()=>{ dw.textContent = di.value ? '· '+fmtDateLong(di.value) : ''; };
        di.addEventListener('input', paint); di.addEventListener('change', paint); paint(); }
      modalRoot.querySelectorAll('[data-co-give]').forEach(b=> b.onclick = ()=>{
        const c = cand[Number(b.dataset.coGive)];
        if(c) save({empNo: c.s.empNo, earnedOn: c.date, kind: c.kind, days: 1, reason: c.kind==='double' ? 'Double shift' : 'Worked on a holiday'}, b);
      });
      document.getElementById('coGrant').onclick = (ev)=>{
        const empNo = document.getElementById('coStaff').value, date = document.getElementById('coDate').value;
        if(date && (date < addDaysISO(todayISO(), -COMP_OFF_VALID) || date > addDaysISO(todayISO(), 62))){ draw('The date can be from '+fmtDateLong(addDaysISO(todayISO(), -COMP_OFF_VALID))+' to '+fmtDateLong(addDaysISO(todayISO(), 62))+'.', true); return; }
        if(!empNo){ draw('Select the staff member.', true); return; }
        if(!date){ draw('Enter the date it was earned.', true); return; }
        save({empNo, earnedOn: date, kind: 'grant', days: parseFloat(document.getElementById('coDays').value)||1, reason: document.getElementById('coReason').value.trim() || 'Given by HR'}, ev.target);
      };
      modalRoot.querySelectorAll('[data-co-remove]').forEach(b=> b.onclick = async ()=>{
        if(!confirm('Remove this comp-off day?')) return;
        b.disabled = true;
        try{ await env.removeCompOff(Number(b.dataset.coRemove)); draw('Comp-off day removed.'); }
        catch(e){ draw('Could not remove: '+((e && e.message) || e), true); }
      });
    };
    draw();
  }
  function applyApprovedLeaveToAttendance(l){""")

# ── 76. reporting managers get the bell too (their own notifications; RLS migration 0037) — e.g. "what's new". ──
rep2("""        (role==='admin' ? '<button class="iconbtn notif-bell" id="adminBellBtn" title="Notifications">&#128276;<span class="notif-count" id="adminBellCount" hidden></span></button>' : '')+""",
     """        ((role==='admin' || role==='manager') ? '<button class="iconbtn notif-bell" id="adminBellBtn" title="Notifications">&#128276;<span class="notif-count" id="adminBellCount" hidden></span></button>' : '')+""")

# ── 77. the bell for everyone (staff too: desktop and phone headers) and sending: administrators to any staff,
#        reporting managers to their own team (RLS migration 0038). ──
rep2("""  function paintBell(){
    const el = document.getElementById('adminBellCount');
    const btn = document.getElementById('adminBellBtn');
    if(!el || !btn) return;
    const open = NOTIFS.filter(n=>!n.doneAt).length;
    const unread = NOTIFS.filter(n=>!n.doneAt && !n.readAt).length;
    el.hidden = !open;
    el.textContent = open;
    btn.classList.toggle('notif-unread', unread>0);
    btn.title = open ? open+' open notification'+(open>1?'s':'')+(unread ? ' ('+unread+' new)' : '') : 'Notifications';
  }""", """  function paintBell(){
    const open = NOTIFS.filter(n=>!n.doneAt).length;
    const unread = NOTIFS.filter(n=>!n.doneAt && !n.readAt).length;
    document.querySelectorAll('.notif-bell').forEach(btn=>{
      const el = btn.querySelector('.notif-count');
      if(el){ el.hidden = !open; el.textContent = open; }
      btn.classList.toggle('notif-unread', unread>0);
      btn.title = open ? open+' open notification'+(open>1?'s':'')+(unread ? ' ('+unread+' new)' : '') : 'Notifications';
    });
  }
  function bellButton(id){ return '<button class="iconbtn notif-bell" id="'+id+'" title="Notifications" aria-label="Notifications">&#128276;<span class="notif-count" hidden></span></button>'; }
  /* who the signed-in account may send to: administrators — all staff; reporting managers — their own team */
  function notifSendPool(){
    const a = currentAdminAccount;
    if(!a) return null;
    if(a.role==='admin') return STAFF.filter(s=>s.active!==false);
    if(a.role==='manager') return STAFF.filter(s=>s.active!==false && s.reportingManager===a.username && s.empNo!==a.username);
    return null;
  }
  function openSendNotification(){
    const pool = (notifSendPool() || []).slice().sort((x,y)=>String(x.name).localeCompare(String(y.name)));
    const isAdmin = currentAdminAccount && currentAdminAccount.role==='admin';
    const picked = new Set();
    const modalRoot = document.getElementById('modalRoot');
    const depts = [...new Set(pool.map(s=>s.department).filter(Boolean))].sort((x,y)=>String(deptName(x)).localeCompare(String(deptName(y))));
    modalRoot.innerHTML = ''+
    '<div class="modal-back" id="modalBack"><div class="modal" style="max-width:760px;">'+
      '<div class="modal-head"><h3 style="font-size:15px;">Send a notification</h3><button class="closebtn" id="modalClose">&#10005;</button></div>'+
      '<div class="modal-body">'+
        '<div class="hint" style="margin-bottom:8px;">'+(isAdmin ? 'Send to any staff member.' : 'Send to the staff who report to you.')+' They see it under the &#128276; bell in their app.</div>'+
        '<div class="section-title">To</div>'+
        '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px;">'+
          '<input class="search" id="nsSearch" placeholder="Search name or Staff Code…" style="flex:1;min-width:180px;">'+
          (isAdmin ? '<select class="search" id="nsUnit"><option value="">All units</option>'+UNITS.filter(u=>!u.suspended).map(u=>'<option value="'+escapeAttr(u.code)+'">'+escapeHTML(u.name)+'</option>').join('')+'</select>' : '')+
          (depts.length>1 ? '<select class="search" id="nsDept"><option value="">All departments</option>'+depts.map(d=>'<option value="'+escapeAttr(d)+'">'+escapeHTML(deptName(d))+'</option>').join('')+'</select>' : '')+
        '</div>'+
        '<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px;"><button class="iconbtn" id="nsAll">Select all shown</button><button class="iconbtn" id="nsNone">Clear</button><span class="hint" id="nsCount" style="margin:0;"></span></div>'+
        '<div class="tbl-scroll" id="nsList" style="max-height:220px;border:1px solid var(--line);border-radius:8px;"></div>'+
        '<div class="form-row" style="margin-top:10px;"><label>Title *</label><input id="nsTitle" maxlength="140" placeholder="e.g. Staff meeting on Monday at 9 AM"></div>'+
        '<div class="form-row"><label>Message</label><textarea id="nsMsg" rows="3" placeholder="What they need to know"></textarea></div>'+
        '<div class="form-row"><label>Steps (optional, one per line)</label><textarea id="nsSteps" rows="3"></textarea></div>'+
        '<div class="error-text" id="nsErr"></div>'+
        '<div style="display:flex;gap:8px;"><button class="iconbtn" id="nsBack">&larr; Back</button><button class="btn" id="nsSend" style="flex:1;">Send</button></div>'+
      '</div>'+
    '</div></div>';
    const shown = ()=>{
      const q = document.getElementById('nsSearch').value.trim().toLowerCase();
      const u = isAdmin ? document.getElementById('nsUnit').value : '';
      const dEl = document.getElementById('nsDept'); const d = dEl ? dEl.value : '';
      return pool.filter(s=>(!u || s.unitCode===u) && (!d || s.department===d) && (!q || String(s.name).toLowerCase().includes(q) || String(s.empNo).includes(q)));
    };
    const drawList = ()=>{
      const list = shown();
      document.getElementById('nsList').innerHTML = list.length ? '<table class="narrow"><tbody>'+list.map(s=>'<tr><td style="width:28px;"><input type="checkbox" data-ns="'+escapeAttr(s.empNo)+'"'+(picked.has(s.empNo)?' checked':'')+' style="width:auto;min-height:0;"></td>'+
        '<td>'+escapeHTML(s.name)+'</td><td class="mono">'+escapeHTML(s.empNo)+'</td><td>'+escapeHTML(deptName(s.department)||'')+'</td></tr>').join('')+'</tbody></table>'
        : '<div class="note" style="margin:8px;">'+(pool.length ? 'No one matches.' : 'No staff to send to.')+'</div>';
      document.getElementById('nsCount').textContent = picked.size+' selected';
      document.querySelectorAll('[data-ns]').forEach(c=> c.onchange = ()=>{ c.checked ? picked.add(c.dataset.ns) : picked.delete(c.dataset.ns); document.getElementById('nsCount').textContent = picked.size+' selected'; });
    };
    ['nsSearch','nsUnit','nsDept'].forEach(id=>{ const el = document.getElementById(id); if(el) el[id==='nsSearch'?'oninput':'onchange'] = drawList; });
    document.getElementById('nsAll').onclick = ()=>{ shown().forEach(s=>picked.add(s.empNo)); drawList(); };
    document.getElementById('nsNone').onclick = ()=>{ picked.clear(); drawList(); };
    document.getElementById('modalClose').onclick = ()=>{ modalRoot.innerHTML=''; };
    document.getElementById('modalBack').addEventListener('click', e=>{ if(e.target.id==='modalBack') modalRoot.innerHTML=''; });
    document.getElementById('nsBack').onclick = ()=> openNotifications();
    document.getElementById('nsSend').onclick = async (ev)=>{
      const err = document.getElementById('nsErr');
      const title = document.getElementById('nsTitle').value.trim();
      if(!picked.size){ err.textContent = 'Select at least one person.'; return; }
      if(!title){ err.textContent = 'Enter a title.'; return; }
      const message = document.getElementById('nsMsg').value.trim();
      const steps = document.getElementById('nsSteps').value.split('\\n').map(x=>x.trim()).filter(Boolean);
      const by = currentAdminAccount ? currentAdminAccount.name : '';
      ev.target.disabled = true; ev.target.textContent = 'Sending…';
      try{
        const n = await env.sendNotifications([...picked].map(empNo=>({empNo, title, message, steps, createdBy: by})));
        modalRoot.innerHTML = '';
        alert('Notification sent to '+n+' staff member'+(n===1?'':'s')+'.');
      }catch(e){
        ev.target.disabled = false; ev.target.textContent = 'Send';
        err.textContent = 'Could not send: '+((e && e.message) || e);
      }
    };
    drawList();
  }""")
rep2("""      (n.steps && n.steps.length ? '<div class="section-title" style="margin:6px 0 2px;">How to fix</div>""",
     """      (n.steps && n.steps.length ? '<div class="section-title" style="margin:6px 0 2px;">Steps</div>""")
rep2("""          '<div class="tabs" style="margin-bottom:10px;">'+
            [['open','Open ('+openCount+')'],['done','Done'],['all','All']]""", """          (notifSendPool() ? '<div style="display:flex;justify-content:flex-end;margin-bottom:8px;"><button class="btn sm" id="notifNewBtn">+ Send a notification</button></div>' : '')+
          '<div class="tabs" style="margin-bottom:10px;">'+
            [['open','Open ('+openCount+')'],['done','Done'],['all','All']]""")
rep2("""      modalRoot.querySelectorAll('[data-notif-filter]').forEach(b=> b.onclick = ()=>{ NOTIFS_FILTER = b.dataset.notifFilter; draw(); });""",
     """      modalRoot.querySelectorAll('[data-notif-filter]').forEach(b=> b.onclick = ()=>{ NOTIFS_FILTER = b.dataset.notifFilter; draw(); });
      const newBtn = document.getElementById('notifNewBtn');
      if(newBtn) newBtn.onclick = ()=> openSendNotification();""")
# staff headers
rep2("""          '<button class="iconbtn" id="changePwBtn">Change password</button>'+""", """          bellButton('staffBellBtn')+
          '<button class="iconbtn" id="changePwBtn">Change password</button>'+""")
rep2("""      '<details class="sp-menu">""", """      '<div style="display:flex;align-items:center;gap:8px;">'+bellButton('staffBellBtnPhone')+
      '<details class="sp-menu">""")
rep2("""          '<div class="sp-ver">'+escapeHTML(versionLine())+'</div></div>'+
      '</details>'+""", """          '<div class="sp-ver">'+escapeHTML(versionLine())+'</div></div>'+
      '</details></div>'+""")
rep2("""    document.getElementById('changePwBtn').onclick = ()=> openChangePasswordModal('staff');""", """    document.getElementById('changePwBtn').onclick = ()=> openChangePasswordModal('staff');
    document.querySelectorAll('#staffBellBtn, #staffBellBtnPhone').forEach(b=>{ b.onclick = ()=> openNotifications(); });
    paintBell(); if(!NOTIFS_LOADED) loadNotifs();""")

# ── 78. WMH attendance register (wmhRegister.js / wmhFile.js): Reports → "WMH attendance register" — the HR team's
#        monthly register (one row per person, a code per day, the register's totals as formulas) as a preview and
#        an Excel download named "<user> WMH <date> <time>.xlsx". Administrators: all staff (unit filter);
#        reporting managers get a Reports tab with only this report, for their own team. Existing reports unchanged. ──
rep2("""    manager: ['overview','planner','tasks','leave'],""", """    manager: ['overview','planner','tasks','leave','reports'],""")
rep2("""    const subtabs = ['payroll','attendance','leave','lateness','overtime','tasks','staff','statutory','audit'];""",
     """    // reporting managers: only the WMH attendance register, for their own team
    const isMgrReports = !!(currentAdminAccount && currentAdminAccount.role==='manager');
    const subtabs = isMgrReports ? ['wmh'] : ['payroll','attendance','leave','lateness','overtime','tasks','staff','statutory','audit','wmh'];
    if(!subtabs.includes(reportsSubTab)) reportsSubTab = subtabs[0];""")
rep2("""    const subLabels = {payroll:'Payroll register', """, """    const subLabels = {wmh:'WMH attendance register', payroll:'Payroll register', """)
rep2("""    ({payroll:renderReportPayroll, """, """    ({wmh:renderReportWmh, payroll:renderReportPayroll, """)
rep2("""  let reportsSubTab = 'payroll';""", """  let reportsSubTab = 'payroll';
  /* usage record (migration 0040): an open is recorded once per app session per pay cycle and scope; every download is recorded */
  const wmhOpenLogged = new Set();
  function wmhLog(action, people, fileName){
    if(!env.logReportUse || !currentAdminAccount) return;
    const isMgr = currentAdminAccount.role==='manager';
    const scope = isMgr ? 'own team' : (adminUnitFilter==='ALL' ? 'all units' : unitName(adminUnitFilter));
    if(action==='open'){ const k = env.cycle.key+'|'+scope; if(wmhOpenLogged.has(k)) return; wmhOpenLogged.add(k); }
    env.logReportUse({report:'wmh', action, userName: currentAdminAccount.name, role: currentAdminAccount.role, cycleKey: env.cycle.key, scope, staffCount: people.length, fileName});
  }
  async function showWmhUsage(){
    const box = document.getElementById('wmhUsage'); if(!box) return;
    box.innerHTML = '<div class="hint">Loading…</div>';
    const rows = await env.reportUsage('wmh');
    const by = new Map();
    rows.forEach(r=>{ const u = by.get(r.email) || {name:r.name, role:r.role, opens:0, downloads:0, last:r.at}; if(r.action==='download') u.downloads++; else u.opens++; by.set(r.email, u); });
    const when = (iso)=> new Date(iso).toLocaleString('en-IN', {day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'});
    box.innerHTML = !rows.length ? '<div class="note">Nobody has opened this report yet.</div>' :
      '<div class="hint" style="margin-bottom:6px;">'+by.size+' people &middot; '+rows.filter(r=>r.action==='open').length+' opens &middot; '+rows.filter(r=>r.action==='download').length+' downloads</div>'+
      '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Name</th><th>Role</th><th>Opened</th><th>Downloaded</th><th>Last used</th></tr></thead><tbody>'+
      [...by.values()].map(u=>'<tr><td>'+escapeHTML(u.name)+'</td><td>'+escapeHTML(u.role==='manager'?'Reporting manager':'Administrator')+'</td><td class="mono">'+u.opens+'</td><td class="mono">'+u.downloads+'</td><td>'+escapeHTML(when(u.last))+'</td></tr>').join('')+
      '</tbody></table></div>'+
      '<details style="margin-top:6px;"><summary class="hint" style="cursor:pointer;">Every use ('+rows.length+')</summary><div class="tbl-scroll"><table class="narrow"><thead><tr><th>When</th><th>Name</th><th>Action</th><th>Scope</th><th>Staff</th><th>File</th></tr></thead><tbody>'+
      rows.map(r=>'<tr><td>'+escapeHTML(when(r.at))+'</td><td>'+escapeHTML(r.name)+'</td><td>'+(r.action==='download'?'Downloaded':'Opened')+'</td><td>'+escapeHTML(r.scope)+'</td><td class="mono">'+(r.staffCount==null?'':r.staffCount)+'</td><td>'+escapeHTML(r.fileName)+'</td></tr>').join('')+
      '</tbody></table></div></details>';
  }
  /* staff in the WMH register: administrators — everyone in the unit filter; reporting managers — their own team */
  function wmhPeople(){
    const isMgr = !!(currentAdminAccount && currentAdminAccount.role==='manager');
    const base = isMgr ? STAFF.filter(s=>s.reportingManager===currentAdminAccount.username && s.empNo!==currentAdminAccount.username) : STAFF;
    return unitFilterStaff(base).filter(s=>s.active!==false).map(e=>({emp: e, result: computeCycle(e.empNo)}));
  }
  function renderReportWmh(){
    const body = document.getElementById('reportsBody');
    const isMgr = !!(currentAdminAccount && currentAdminAccount.role==='manager');
    const people = wmhPeople();
    const sheets = buildRegister({people, cycle: env.cycle, today: todayISO(), names: {dept: deptName, desg: desgName, unit: unitName}});
    const [first, last] = sheets.length ? sheets[0].dayCols : [6, 5];
    const cell = (v)=> '<td class="mono wmh-c wmh-'+(v==='\\\\' ? 'bs' : v==='/' ? 'sl' : escapeAttr(String(v)))+'">'+escapeHTML(String(v))+'</td>';
    body.innerHTML = ''+
      '<div class="emp-toolbar"><div class="section-title" style="margin:0;">WMH attendance register</div>'+
        '<button class="btn sm" id="wmhDownloadBtn"'+(people.length?'':' disabled')+'>Download Excel</button></div>'+
      '<div class="hint" style="margin-bottom:8px;">'+(isMgr ? 'Your team' : (adminUnitFilter==='ALL' ? 'All units' : unitName(adminUnitFilter)))+' &middot; pay cycle '+fmtDate(env.cycle.start)+' – '+fmtDate(env.cycle.end)+
        ' &middot; '+people.length+' staff &middot; the file is named after you with the date and time.</div>'+
      (sheets.length ? sheets.map(s=>
        '<div class="section-title" style="margin-top:12px;">'+escapeHTML(s.name)+' ('+s.rows+')</div>'+
        '<div class="tbl-scroll wmh-grid"><table class="narrow"><thead>'+
          '<tr>'+s.aoa[1].slice(0, last+1).map((h,i)=>'<th'+(i>=first?' class="wmh-d"':'')+'>'+escapeHTML(String(h))+(i>=first ? '<br><span class="hint" style="margin:0;font-weight:400;">'+escapeHTML(String(s.aoa[2][i]).slice(0,2))+'</span>' : '')+'</th>').join('')+
          SUMMARY_HEADS.map(h=>'<th>'+escapeHTML(h.replace('No of Days ','').replace('Total No- of days ',''))+'</th>').join('')+'<th>Remarks</th></tr>'+
        '</thead><tbody>'+
          s.aoa.slice(3).map(r=>'<tr>'+r.slice(0, first).map((v,i)=>'<td'+(i===2?' class="mono"':'')+'>'+escapeHTML(String(v))+'</td>').join('')+
            r.slice(first, last+1).map(cell).join('')+
            r.slice(last+1, last+1+SUMMARY_HEADS.length).map(v=>'<td class="mono">'+escapeHTML(String(v))+'</td>').join('')+
            '<td class="note">'+escapeHTML(String(r[r.length-1]))+'</td></tr>').join('')+
        '</tbody></table></div>').join('')
      : '<div class="note">'+(isMgr ? 'No staff report to you yet.' : 'No staff in this selection.')+'</div>')+
      '<div class="footnote">Codes: '+WMH_CODES.map(c=>'<b>'+escapeHTML(c[0])+'</b> '+escapeHTML(c[1])).join(' &middot; ')+' &middot; blank = not imported yet, after today, or before joining. '+
        'The totals are the register\\'s own formulas (Days Worked, NH, OFF, CL, LOP, Payable, Calendar days). Late-arrival loss of pay and double-shift extra pay are in the remarks.'+
        (isMgr ? ' You see the staff who report to you.' : ' Use the unit filter at the top to make the file for one unit.')+'</div>'+
      (isMgr ? '' : '<div class="section-title" style="margin-top:14px;">Who uses this report <button class="btn sm ghost" id="wmhUsageBtn">Show</button></div><div id="wmhUsage"></div>');
    wmhLog('open', people);
    const ub = document.getElementById('wmhUsageBtn');
    if(ub) ub.onclick = ()=>{ ub.textContent = 'Refresh'; showWmhUsage(); };
    const btn = document.getElementById('wmhDownloadBtn');
    if(btn) btn.onclick = async ()=>{
      btn.disabled = true; const label = btn.textContent; btn.textContent = 'Preparing…';
      try{
        const f = await import('./wmhFile.js');
        const now = new Date();
        const who = currentAdminAccount ? currentAdminAccount.name : 'User';
        const bytes = f.writeWmhXlsx(sheets, {generatedBy: who, generatedAt: now.toLocaleString('en-IN')});
        const fileName = wmhFileName(who, now);
        saveBytes(fileName, bytes, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
        wmhLog('download', people, fileName);
      }catch(e){ alert('Could not make the register: '+((e && e.message) || e)); }
      btn.disabled = false; btn.textContent = label;
    };
  }""")

# ── 79. Login & usage report (loginReport.js / loginFile.js, migration 0041) — administrators only: Reports →
#        "Login & usage": every account's sign-ins (time, how long in use, device), days used, screens used, who has
#        never signed in; filter by dates, role and search; Excel download. Every screen opened (admin tabs, report
#        tabs, staff tabs) is recorded once per app load per day via env.logScreen. ──
rep2("""    const subtabs = isMgrReports ? ['wmh'] : ['payroll','attendance','leave','lateness','overtime','tasks','staff','statutory','audit','wmh'];""",
     """    const subtabs = isMgrReports ? ['wmh'] : ['payroll','attendance','leave','lateness','overtime','tasks','staff','statutory','audit','wmh','logins'];""")
rep2("""    const subLabels = {wmh:'WMH attendance register', """, """    const subLabels = {logins:'Login & usage', wmh:'WMH attendance register', """)
rep2("""    ({wmh:renderReportWmh, """, """    ({logins:renderReportLogins, wmh:renderReportWmh, """)
rep2("""    const tabs = ADMIN_TABS_BY_ROLE[role];
    if(!tabs.includes(adminTab)) adminTab = tabs[0];""", """    const tabs = ADMIN_TABS_BY_ROLE[role];
    if(!tabs.includes(adminTab)) adminTab = tabs[0];
    screenUsed((role==='admin' ? 'Admin' : 'Manager')+' · '+({overview:'Overview', staff:'Staff Master', masters:'Masters', shiftmaster:'Shift Master', ledger:'Shift Ledger', planner:'Shift Planner', tasks:'Tasks', leave:'Leave & Permission', salary:'Salary', reports:'Reports'}[adminTab] || adminTab));""")
rep2("""    if(staffTab==='payslip' && staffSalaryHidden()) staffTab = 'overview';""", """    if(staffTab==='payslip' && staffSalaryHidden()) staffTab = 'overview';
    screenUsed('Staff · '+({overview:'Home', ledger:'Shift Ledger', tasks:'Tasks', leave:'Leave', payslip:'Payslip'}[staffTab] || staffTab));""")
rep2("""  let reportsSubTab = 'payroll';""", """  let reportsSubTab = 'payroll';
  /* screens opened, for the Login & usage report: once per app load per screen per day */
  const screensSeen = new Set();
  function screenUsed(name){
    if(!env.logScreen || !name) return;
    const k = todayISO()+'|'+name; if(screensSeen.has(k)) return; screensSeen.add(k);
    env.logScreen(name);
  }
  /* ── Login & usage (administrators only) ── */
  const loginRep = {from: '', to: '', role: 'all', q: '', data: null, loading: false, open: null};
  function istISO(d){ return new Date(d.getTime() + 330*60000).toISOString().slice(0,10); }
  async function loadLoginReport(){
    loginRep.loading = true; renderReportLogins();
    try{ loginRep.data = await env.loginReport(loginRep.from, loginRep.to); }
    catch(e){ loginRep.data = null; alert('Could not load the report: '+((e && e.message) || e)); }
    loginRep.loading = false; renderReportLogins();
  }
  function renderReportLogins(){
    const body = document.getElementById('reportsBody'); if(!body) return;
    if(!currentAdminAccount || currentAdminAccount.role!=='admin'){ body.innerHTML = '<div class="note">Administrators only.</div>'; return; }
    if(!loginRep.from){ const now = new Date(); loginRep.to = istISO(now); loginRep.from = istISO(new Date(now.getTime() - 29*86400000)); }
    if(!loginRep.data && !loginRep.loading){ loadLoginReport(); return; }
    screenUsed('Admin · Reports · Login & usage');
    const when = (iso)=> iso ? new Date(iso).toLocaleString('en-IN', {timeZone:'Asia/Kolkata', day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'}) : '—';
    let rows = loginRep.data ? summarizeLogins(loginRep.data, {role: loginRep.role}) : [];
    const q = loginRep.q.trim().toLowerCase();
    if(q) rows = rows.filter(r=> (String(r.person.name)+' '+(r.person.empNo||'')).toLowerCase().includes(q));
    const t = loginTotals(rows);
    const badge = (s)=> '<span class="badge '+(s==='Used' ? 'teal' : s==='Never signed in' ? 'rose' : 'amber')+'">'+escapeHTML(s)+'</span>';
    body.innerHTML = ''+
      '<div class="emp-toolbar" style="flex-wrap:wrap;gap:8px;"><div class="section-title" style="margin:0;">Login &amp; usage</div>'+
        '<label class="hint" style="margin:0;">From <input type="date" class="search" id="lrFrom" value="'+loginRep.from+'" style="min-width:0;"></label>'+
        '<label class="hint" style="margin:0;">To <input type="date" class="search" id="lrTo" value="'+loginRep.to+'" style="min-width:0;"></label>'+
        '<select class="search" id="lrRole" style="min-width:150px;">'+[['all','Everyone'],['manager','Reporting managers'],['staff','Staff'],['admin','Administrators']].map(o=>'<option value="'+o[0]+'"'+(loginRep.role===o[0]?' selected':'')+'>'+o[1]+'</option>').join('')+'</select>'+
        '<input class="search" id="lrQ" placeholder="Search name or code" value="'+escapeAttr(loginRep.q)+'" style="min-width:170px;">'+
        '<button class="btn sm ghost" id="lrReload">'+(loginRep.loading ? 'Loading…' : 'Refresh')+'</button>'+
        '<button class="btn sm" id="lrDownload"'+(rows.length ? '' : ' disabled')+'>Download Excel</button></div>'+
      (loginRep.loading && !loginRep.data ? '<div class="hint">Loading…</div>' :
      '<div class="stat-row" style="display:flex;gap:10px;flex-wrap:wrap;margin:8px 0 12px;">'+
        [['People', t.people], ['Used the app', t.used], ['Not in this period', t.notInPeriod], ['Never signed in', t.never], ['Sign-ins', t.signIns]]
          .map(x=>'<div class="card pad" style="padding:10px 14px;min-width:120px;"><div class="hint" style="margin:0;">'+x[0]+'</div><div style="font-size:20px;font-weight:600;">'+x[1]+'</div></div>').join('')+'</div>'+
      '<div class="tbl-scroll"><table class="narrow"><thead><tr><th>Name</th><th>Code</th><th>Role</th><th>Unit</th><th>Status</th><th>Sign-ins</th><th>Days used</th><th>Time in use</th><th>Last sign-in</th><th>Last active</th><th>Device</th><th>Most used screens</th></tr></thead><tbody>'+
        (rows.length ? rows.map((r,i)=>'<tr class="lr-row" data-i="'+i+'" style="cursor:pointer;"><td>'+escapeHTML(r.person.name)+'</td><td class="mono">'+escapeHTML(r.person.empNo||'')+'</td><td>'+escapeHTML(r.person.role)+'</td><td>'+escapeHTML(r.person.unit ? unitName(r.person.unit) : '')+'</td><td>'+badge(r.status)+'</td>'+
          '<td class="mono">'+r.signIns+'</td><td class="mono">'+r.daysActive+'</td><td class="mono">'+fmtLoginMinutes(r.activeMin)+'</td><td>'+when(r.lastIn || (r.status!=='Used' ? r.person.lastSignIn : null))+'</td><td>'+when(r.lastActive)+'</td>'+
          '<td>'+escapeHTML(r.devices.join(', '))+'</td><td class="note">'+escapeHTML(r.screens.slice(0,3).map(s=>s.screen.replace(/^(Admin|Manager|Staff) · /,'')+' ('+s.uses+')').join(', '))+'</td></tr>'+
          (loginRep.open===i ? '<tr><td colspan="12" style="background:var(--st-grey-bg);">'+
            '<div class="hint" style="margin:4px 0;">Sign-ins in this period</div>'+
            (r.logins.length ? '<table class="narrow"><thead><tr><th>Signed in</th><th>Last active</th><th>Signed out</th><th>Time in use</th><th>Device</th></tr></thead><tbody>'+
              r.logins.map(l=>'<tr><td>'+when(l.in)+'</td><td>'+when(l.lastActive)+'</td><td>'+(l.out ? when(l.out) : 'still signed in')+'</td><td class="mono">'+fmtLoginMinutes(loginActiveMinutes(l))+'</td><td>'+escapeHTML(loginDevice(l.agent))+'</td></tr>').join('')+'</tbody></table>' : '<div class="note">No sign-in in this period.</div>')+
            (r.screens.length ? '<div class="hint" style="margin:8px 0 4px;">Screens used (times opened)</div><div class="note">'+escapeHTML(r.screens.map(s=>s.screen+' ('+s.uses+')').join(' · '))+'</div>' : '')+
          '</td></tr>' : '')).join('')
        : '<tr><td colspan="12" class="note">Nobody matches.</td></tr>')+
      '</tbody></table></div>'+
      '<div class="footnote">Click a person to see each sign-in. A sign-in is counted when someone signs in on a device; staying signed in on a phone and coming back later counts as the same sign-in, with its last-active time updated. Time in use = from sign-in to its last activity (at most 12 h each). Screens are recorded from today\\'s version of the app onward. India time. Administrators only.</div>');
    const g = (id)=>document.getElementById(id);
    const reload = ()=>{ loginRep.data = null; loginRep.open = null; loadLoginReport(); };
    if(g('lrFrom')) g('lrFrom').onchange = (e)=>{ loginRep.from = e.target.value || loginRep.from; reload(); };
    if(g('lrTo')) g('lrTo').onchange = (e)=>{ loginRep.to = e.target.value || loginRep.to; reload(); };
    if(g('lrRole')) g('lrRole').onchange = (e)=>{ loginRep.role = e.target.value; loginRep.open = null; renderReportLogins(); };
    if(g('lrQ')) g('lrQ').oninput = (e)=>{ loginRep.q = e.target.value; loginRep.open = null; const pos = e.target.selectionStart; renderReportLogins(); const n = g('lrQ'); if(n){ n.focus(); n.setSelectionRange(pos, pos); } };
    if(g('lrReload')) g('lrReload').onclick = reload;
    body.querySelectorAll('.lr-row').forEach(tr=> tr.onclick = ()=>{ const i = +tr.dataset.i; loginRep.open = loginRep.open===i ? null : i; renderReportLogins(); });
    if(g('lrDownload')) g('lrDownload').onclick = async ()=>{
      const btn = g('lrDownload'); btn.disabled = true;
      try{
        const f = await import('./loginFile.js'); const now = new Date();
        const bytes = f.writeLoginXlsx(rows, {from: loginRep.from, to: loginRep.to, generatedBy: currentAdminAccount.name, generatedAt: now.toLocaleString('en-IN'), names: {unit: (c)=> c ? unitName(c) : '', dept: (c)=> c ? deptName(c) : ''}});
        saveBytes(loginFileName(currentAdminAccount.name, now), bytes, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
      }catch(e){ alert('Could not make the file: '+((e && e.message) || e)); }
      btn.disabled = false;
    };
  }""")

# ── 80. (a) Double shifts whose OUT punch is the next day (Morning + Night 08:00 → 08:00): rows carry outNextDay
#        from punches.js, so hours worked count the full span. (b) Employer contribution (PF 12 %, ESI 3.27 % —
#        Payroll Settings): shown separately from the employee's deductions on the Salary screen and the Statutory
#        report, and on the payslip only in the admin view (staff see their own payslip without it). ──
rep2("""      const row = {date:rec.date, status:rec.status, shift:null, inTime:rec.in||'', outTime:rec.out||'',""",
     """      const row = {date:rec.date, status:rec.status, shift:null, inTime:rec.in||'', outTime:rec.out||'', outNextDay: !!rec.outNextDay,""")
rep2("""      workedMin: rows.reduce((t,r)=> t + (r.status==='P' ? minutesWorked(r.inTime, r.outTime) : 0), 0),""",
     """      workedMin: rows.reduce((t,r)=> t + (r.status==='P' ? minutesWorked(r.inTime, r.outTime, r.outNextDay) : 0), 0),""")
rep2("""        '<td class="mono">'+(r.status==='P' && minutesWorked(r.inTime, r.outTime) ? fmtHours(minutesWorked(r.inTime, r.outTime)) : '—')+'</td>'+""",
     """        '<td class="mono">'+(r.status==='P' && minutesWorked(r.inTime, r.outTime, r.outNextDay) ? fmtHours(minutesWorked(r.inTime, r.outTime, r.outNextDay)) : '—')+'</td>'+""")
rep2("""(minutesWorked(r.inTime, r.outTime) ? ' &middot; '+fmtHours(minutesWorked(r.inTime, r.outTime)) : '')""",
     """(minutesWorked(r.inTime, r.outTime, r.outNextDay) ? ' &middot; '+fmtHours(minutesWorked(r.inTime, r.outTime, r.outNextDay)) : '')""")

# Payroll Settings: employer rates
rep2("""      '<div class="form-row"><label>Employee contribution (% of gross)</label><input id="psPfRate" type="number" min="0" step="0.1" value="'+p.pf.rate+'"></div>'+""",
     """      '<div class="form-row"><label>Employee contribution (% of gross)</label><input id="psPfRate" type="number" min="0" step="0.1" value="'+p.pf.rate+'"></div>'+
      '<div class="form-row"><label>Employer contribution (%)</label><input id="psPfEmpRate" type="number" min="0" step="0.01" value="'+(p.pf.employerRate ?? 12)+'"></div>'+""")
rep2("""      '<div class="form-row"><label>Employee contribution (% of gross)</label><input id="psEsiRate" type="number" min="0" step="0.05" value="'+p.esi.rate+'"></div>'+""",
     """      '<div class="form-row"><label>Employee contribution (% of gross)</label><input id="psEsiRate" type="number" min="0" step="0.05" value="'+p.esi.rate+'"></div>'+
      '<div class="form-row"><label>Employer contribution (% of gross)</label><input id="psEsiEmpRate" type="number" min="0" step="0.01" value="'+(p.esi.employerRate ?? 3.27)+'"></div>'+""")
rep2("""      p.pf.rate = parseFloat(document.getElementById('psPfRate').value) || 0;""",
     """      p.pf.rate = parseFloat(document.getElementById('psPfRate').value) || 0;
      { const v = parseFloat(document.getElementById('psPfEmpRate').value); p.pf.employerRate = isFinite(v) ? v : 12; }""")
rep2("""      p.esi.rate = parseFloat(document.getElementById('psEsiRate').value) || 0;""",
     """      p.esi.rate = parseFloat(document.getElementById('psEsiRate').value) || 0;
      { const v = parseFloat(document.getElementById('psEsiEmpRate').value); p.esi.employerRate = isFinite(v) ? v : 3.27; }""")

# payslip: employer section only in the admin view
rep2("""    return {emp, result, slip, monthLabel: month+' - '+year, fileMonth: month+'-'+year,""",
     """    return {emp, result, slip, monthLabel: month+' - '+year, fileMonth: month+'-'+year, showEmployer: employerVisible(),""")
rep2("""  function psAmt(v){ return Math.round(Number(v)||0).toLocaleString('en-IN'); }""",
     """  function psAmt(v){ return Math.round(Number(v)||0).toLocaleString('en-IN'); }
  /* employer contribution and cost to company: administrators, in the admin view only (not on staff screens) */
  function employerVisible(){ return !!(adminLoggedIn && currentAdminAccount && currentAdminAccount.role==='admin' && !adminView.classList.contains('hidden')); }""")
rep2("""        '<tr class="band"><td colspan="4" class="center">Employer Contribution</td></tr>'+
        '<tr><td class="lbl">EPF</td><td class="num">'+psAmt(s.employerPf)+'</td><td class="lbl">ESI</td><td class="num">'+psAmt(s.employerEsi)+'</td></tr>'+
        '<tr class="band"><td colspan="2" class="center">Cost to Company</td><td colspan="2" class="center">'+psAmt(s.ctc)+'</td></tr>'+""",
     """        (d.showEmployer ?
        '<tr class="band"><td colspan="4" class="center">Employer Contribution</td></tr>'+
        '<tr><td class="lbl">EPF ('+(PAYROLL_SETTINGS.pf.employerRate ?? 12)+'%)</td><td class="num">'+psAmt(s.employerPf)+'</td><td class="lbl">ESI ('+(PAYROLL_SETTINGS.esi.employerRate ?? 3.27)+'%)</td><td class="num">'+psAmt(s.employerEsi)+'</td></tr>'+
        '<tr class="band"><td colspan="2" class="center">Cost to Company</td><td colspan="2" class="center">'+psAmt(s.ctc)+'</td></tr>' : '')+""")
rep2("""        B([{content:'Employer Contribution', colSpan:4, styles:{halign:'center'}}]),
        ['EPF', psAmt(s.employerPf), 'ESI', psAmt(s.employerEsi)],
        B([{content:'Cost to Company', colSpan:2, styles:{halign:'center'}}, {content:psAmt(s.ctc), colSpan:2, styles:{halign:'center'}}]),""",
     """        ...(d.showEmployer ? [
        B([{content:'Employer Contribution', colSpan:4, styles:{halign:'center'}}]),
        ['EPF ('+(PAYROLL_SETTINGS.pf.employerRate ?? 12)+'%)', psAmt(s.employerPf), 'ESI ('+(PAYROLL_SETTINGS.esi.employerRate ?? 3.27)+'%)', psAmt(s.employerEsi)],
        B([{content:'Cost to Company', colSpan:2, styles:{halign:'center'}}, {content:psAmt(s.ctc), colSpan:2, styles:{halign:'center'}}]),
        ] : []),""")

# Salary screen: employer contribution beside (not inside) the employee figures
rep2("""    const netPayable = rows.reduce((s,x)=>s+x.r.summary.finalNet,0);
    body.innerHTML = ''+
    salaryLockBar()+""", """    const netPayable = rows.reduce((s,x)=>s+x.r.summary.finalNet,0);
    const live = rows.filter(x=>!x.r.noAttendance);
    const erPf = live.reduce((s,x)=>s+(x.r.summary.employerPf||0),0), erEsi = live.reduce((s,x)=>s+(x.r.summary.employerEsi||0),0);
    body.innerHTML = ''+
    salaryLockBar()+""")
rep2("""      stat('Net payable', fmtMoney(netPayable), 'teal')+
    '</div>'+""", """      stat('Net payable', fmtMoney(netPayable), 'teal')+
    '</div>'+
    '<div class="section-title" style="margin-top:4px;">Employer contribution <span class="hint" style="font-weight:400;">— paid by the hospital on top of salary; not deducted from staff</span></div>'+
    '<div class="stats">'+
      stat('Employer PF ('+(PAYROLL_SETTINGS.pf.employerRate ?? 12)+'%)', fmtMoney(erPf))+
      stat('Employer ESI ('+(PAYROLL_SETTINGS.esi.employerRate ?? 3.27)+'%)', fmtMoney(erEsi))+
      stat('Total employer contribution', fmtMoney(erPf+erEsi), 'teal')+
      stat('Cost to company', fmtMoney(live.reduce((s,x)=>s+x.r.summary.grossPay,0)+erPf+erEsi))+
    '</div>'+""")
rep2("""    '<div class="tbl-scroll"><table><thead><tr><th>Code</th><th>Name</th><th>Department</th><th>Gross</th><th>Late/LOP</th><th>Statutory</th><th>OT</th><th>Net payable</th><th></th></tr></thead><tbody>'+""",
     """    '<div class="tbl-scroll"><table><thead><tr><th>Code</th><th>Name</th><th>Department</th><th>Gross</th><th>Late/LOP</th><th>Statutory</th><th>OT</th><th>Net payable</th><th>Employer PF</th><th>Employer ESI</th><th></th></tr></thead><tbody>'+""")
rep2("""      '<td colspan="5" class="hint">No attendance in this pay cycle</td><td></td></tr>'""",
     """      '<td colspan="7" class="hint">No attendance in this pay cycle</td><td></td></tr>'""")
rep2("""      '<td class="mono">'+fmtMoney(r.summary.finalNet)+'</td>'+
      '<td style="white-space:nowrap;"><button class="iconbtn" data-adjust=""", """      '<td class="mono">'+fmtMoney(r.summary.finalNet)+'</td>'+
      '<td class="mono">'+(r.summary.employerPf>0.5?fmtMoney(r.summary.employerPf):'—')+'</td>'+
      '<td class="mono">'+(r.summary.employerEsi>0.5?fmtMoney(r.summary.employerEsi):'—')+'</td>'+
      '<td style="white-space:nowrap;"><button class="iconbtn" data-adjust=""")
# Statutory report: employer PF / ESI columns, separate from the employee's
rep2("""    const headers = ['Staff code','Name','Gross','PF','ESI','Professional Tax','Other','Total statutory'];""",
     """    const headers = ['Staff code','Name','Gross','PF','ESI','Professional Tax','Other','Total statutory','Employer PF','Employer ESI','Total employer'];
    const erPfT = rows.reduce((s,x)=>s+(x.r.summary.employerPf||0),0), erEsiT = rows.reduce((s,x)=>s+(x.r.summary.employerEsi||0),0);""")
rep2("""      '<div class="stats">'+stat('Total PF', fmtMoney(totalPF))+stat('Total ESI', fmtMoney(totalESI))+stat('Total PT', fmtMoney(totalPT))+'</div>'+""",
     """      '<div class="section-title" style="margin:0 0 6px;">Employee contribution (deducted from salary)</div>'+
      '<div class="stats">'+stat('Total PF', fmtMoney(totalPF))+stat('Total ESI', fmtMoney(totalESI))+stat('Total PT', fmtMoney(totalPT))+'</div>'+
      '<div class="section-title" style="margin:0 0 6px;">Employer contribution (paid by the hospital)</div>'+
      '<div class="stats">'+stat('Employer PF ('+(PAYROLL_SETTINGS.pf.employerRate ?? 12)+'%)', fmtMoney(erPfT))+stat('Employer ESI ('+(PAYROLL_SETTINGS.esi.employerRate ?? 3.27)+'%)', fmtMoney(erEsiT))+stat('Total employer', fmtMoney(erPfT+erEsiT), 'teal')+'</div>'+""")
rep2("""<td class="mono">'+fmtMoney(s.statutoryDeduction)+'</td></tr>'; }).join('')""",
     """<td class="mono">'+fmtMoney(s.statutoryDeduction)+'</td><td class="mono">'+fmtMoney(s.employerPf||0)+'</td><td class="mono">'+fmtMoney(s.employerEsi||0)+'</td><td class="mono">'+fmtMoney((s.employerPf||0)+(s.employerEsi||0))+'</td></tr>'; }).join('')""")
rep2("""s.otherDeduction.toFixed(2),s.statutoryDeduction.toFixed(2)]; }));""",
     """s.otherDeduction.toFixed(2),s.statutoryDeduction.toFixed(2),(s.employerPf||0).toFixed(2),(s.employerEsi||0).toFixed(2),((s.employerPf||0)+(s.employerEsi||0)).toFixed(2)]; }));""")

module = '''// @ts-nocheck
/* ============================================================================
 * WestMed Payroll System — screens and payroll logic.
 *
 * This is the approved Selvantra HRMS prototype, ported line-for-line so every
 * screen, calculation and wording stays exactly as the customer signed off.
 * Generated by scripts/port_prototype.py — the only changes are:
 *   • data is loaded from / saved to Supabase (see ./data.ts), not hard-coded
 *   • sign-in, sign-out and password changes go through Supabase Auth (./auth.ts)
 *   • new leave / task IDs come from the database; "today" uses local (IST) date
 *   • an in-progress pay cycle uses its full length for per-day rates
 *   • demo shortcuts (sample IDs, demo passwords) and fake attendance removed
 * ========================================================================== */
import type { HrEnv, HrController, HrWho } from './types';
import { attendanceByUnit, attendanceCalendar } from './attendanceChart.js';
import { normalizePunches, normalizeAttendance, mergeAttendanceRecord, planFor, weeklyOffOn, shiftContext } from './punches.js';
import { HELP, HELP_ORDER, HELP_GROUPS, helpKey } from './helpContent.js';
import { PLAN_OFF, defaultPlanCode, plannedCode, buildPlanSheet, buildPlanBook, readPlanBook, planChanges, planChoices, managerResolver } from './shiftPlan.js';
import { revokeWindowStart, canRevoke, attendanceAfterRevoke, snapshotDay, absencesForLeave } from './leaveRevoke.js';
import { upcomingDays } from './staffToday.js';
import { minutesWorked, fmtHours } from './workHours.js';
import { MANAGERS, shiftAllowed, shiftsForStaff, departmentsLabel } from './shiftScope.js';
import { lateRule, addLateDay, lateDayNote, extraDaysFor, fmtDays } from './lateRule.js';
import { HALF_DAY, COMP_OFF as COMP_OFF_TYPE, COMP_OFF_VALID_DAYS as COMP_OFF_VALID, halfDayAllowed, halfDayStartMin, halfLabel, compOffExpiry, compOffBalance } from './leaveExtras.js';
import { buildRegister, wmhFileName, WMH_CODES, SUMMARY_HEADS } from './wmhRegister.js';
import { summarize as summarizeLogins, totals as loginTotals, fmtMinutes as fmtLoginMinutes, activeMinutes as loginActiveMinutes, deviceOf as loginDevice, loginFileName } from './loginReport.js';
import { translateText } from './staffTamil.js';
import { leaveUpdates, markSeen, updateText } from './staffNotices.js';
import { fileUnit, multiUnitGaps, coverage, ranges, skipOtherUnitBlank } from './multiUnit.js';
import { parsePunchMonitor, looksLikeName } from './punchMonitor.js';
import { earningsLines, pfBase, cycleAdjustments, statutory, buildPayslip } from './payslip.js';
const LETTERHEAD_URL = '/payslip/westmed-letterhead.png';
const LETTERHEAD_UNIT2_URL = '/payslip/westmed-letterhead-unit2.png';
const PAYSLIP_PRINT_CSS = '@page{size:A5 landscape;margin:6mm}body{margin:0;font-family:Arial,sans-serif;color:#111;-webkit-print-color-adjust:exact;print-color-adjust:exact}.ps-doc{border:2px solid #111}.ps-head{text-align:center;padding:4px;border-bottom:1px solid #111}.ps-head img{max-height:80px;max-width:100%}.ps-tbl{width:100%;border-collapse:collapse;font-size:10px}.ps-tbl td,.ps-tbl th{border:1px solid #111;padding:3px 6px;text-align:left}.ps-tbl .num,.ps-tbl .center{text-align:center}.ps-title,.ps-sub{text-align:center!important}.band td{background:#fff200;font-weight:700}.lbl{font-weight:700}.strong{font-weight:700}.foot{font-weight:700;padding:8px}';

export function mountHrms(root: HTMLElement, env: HrEnv): HrController {
  root.innerHTML = SHELL;
  function letterheadFor(e){
    const code = e && e.unitCode; const idx = UNITS.findIndex(u=>u.code===code);
    const nm = String(unitName(code)||'').toLowerCase();
    return (code==='U2' || idx===1 || /unit\\s*-?\\s*2\\b/.test(nm)) ? LETTERHEAD_UNIT2_URL : LETTERHEAD_URL;
  }
  const pad2 = (n) => String(n).padStart(2, '0');
  const todayISO = () => { const d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); };

''' + '\n'.join('  ' + l if l else l for l in script.split('\n')) + '''

  /* ================= live-app controller ================= */
  /* the module menu lives in the top bar; each workspace fills it when it renders */
  function setTopNav(items, active, onPick){
    const nav = document.getElementById('topNav');
    if(!nav) return;
    nav.innerHTML = (items||[]).map(i=>'<button data-nav="'+i.key+'" class="topnav-item'+(i.key===active?' active':'')+'"'+(i.key===active?' aria-current="page"':'')+'>'+i.label+'</button>').join('');
    nav.querySelectorAll('[data-nav]').forEach(b=> b.onclick = ()=> onPick(b.dataset.nav));
  }
  /* "v1.1.0.03 · Released 29 Oct 2026, 7:15 am" — from package.json via the build (env.build) */
  function versionText(){
    const b = env.build || {};
    if(!b.version) return '';
    const d = b.releasedAt ? new Date(b.releasedAt) : null;
    const when = d && !isNaN(d.getTime()) ? d.toLocaleString('en-IN', {day:'2-digit', month:'short', year:'numeric', hour:'numeric', minute:'2-digit'}) : '';
    return 'v'+b.version + (when ? ' · Released '+when : '');
  }
  function showView(which){
    setTopNav([]);
    document.querySelectorAll('#roleSwitch button').forEach(b=>b.classList.toggle('active', b.dataset.role===which));
    if(which==='admin'){ staffView.classList.add('hidden'); adminView.classList.remove('hidden'); renderAdmin(); }
    else { adminView.classList.add('hidden'); staffView.classList.remove('hidden'); currentStaff ? renderStaffDashboard() : renderStaffLogin(); }
  }
  function currentView(){ return adminView.classList.contains('hidden') ? 'staff' : 'admin'; }
  function renderCycleSelect(){
    const ver = document.getElementById('appVersion');
    if(ver) ver.textContent = versionText();
    const sel = document.getElementById('cycleSel');
    sel.innerHTML = env.cycles.map(c=>'<option value="'+c.key+'" '+(c.key===env.cycle.key?'selected':'')+'>'+c.label+'</option>').join('');
    sel.onchange = (e)=> env.setCycle(e.target.value);
  }
  function applySession(who: HrWho | null, fresh: boolean){
    const prevView = currentView();
    currentStaff = null; adminLoggedIn = false; currentAdminAccount = null;
    if(fresh){ NOTIFS = []; NOTIFS_LOADED = false; }
    if(who){
      if(who.empNo && findStaff(who.empNo)) currentStaff = who.empNo;
      if(who.role==='admin'){ adminLoggedIn = true; currentAdminAccount = {username:'admin', name: who.name || 'Administrator', role:'admin'}; }
      else if(who.role==='manager'){ adminLoggedIn = true; currentAdminAccount = {username: who.empNo, name: who.name, role:'manager'}; }
      if(fresh && currentAdminAccount) adminTab = ADMIN_TABS_BY_ROLE[currentAdminAccount.role][0];
    }
    renderCycleSelect();
    if(fresh) showView(adminLoggedIn && prevView==='admin' ? 'admin' : (currentStaff ? 'staff' : (adminLoggedIn ? 'admin' : prevView)));
    else showView(prevView);
  }
  function rerender(){
    CYCLE_LABEL_JS = env.cycle.label;
    renderCycleSelect();
    showView(currentView());
  }
  function setSyncStatus(text, isError){
    const el = document.getElementById('hrSyncStatus');
    if(!el) return;
    el.textContent = text || '';
    el.classList.toggle('hidden', !text);
    el.classList.toggle('error', !!isError);
  }
  // every click / edit may change data → let the app save the difference
  const onInteract = ()=> setTimeout(()=> env.scheduleSync(), 0);
  root.addEventListener('click', onInteract);
  root.addEventListener('change', onInteract);

  renderCycleSelect();
  renderStaffLogin();

  return {
    applySession,
    rerender,
    takeover: handleSessionTakeover,
    setSyncStatus,
    destroy(){ root.removeEventListener('click', onInteract); root.removeEventListener('change', onInteract); root.innerHTML = ''; },
  };
}

const SHELL = `''' + SHELL + '''`;
'''
open(OUT, 'w').write(module)
print('ok', len(module.splitlines()), 'lines')
