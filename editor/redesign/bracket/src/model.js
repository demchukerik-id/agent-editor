// Turns the real system snapshot (research/data/system-snapshot.js) into the shape the UI draws.
(function () {
  const S = window.SNAPSHOT, SP = {};
  Object.entries(window.SNAPSHOT_SPRITES || {}).forEach(([k, v]) => { SP[k] = Array.isArray(v) ? v : v.px; });
  const LANGS = ['Detect automatically', 'English', 'Ukrainian', 'Russian', 'Spanish', 'French', 'German', 'Portuguese', 'Italian', 'Polish'];

  // Every roster agent by id, plus a name+version index to find past days' agents.
  const agents = {}, byName = {};
  S.roster.columns.forEach(c => (c.agents || []).forEach(a => {
    agents[a.id] = { name: a.name, ver: a.ver, open: a.open, color: a.color, px: SP[a.sprite], size: a.bytes, sizeLabel: a.size, project: c.name };
    byName[`${a.name} ${a.ver}`] = agents[a.id];
  }));
  const projectOf = s => s.project || (byName[`${s.name} ${s.ver}`] || {}).project || '';

  const sessions = S.sessions.map(s => ({
    name: s.name, ver: s.ver, open: s.open, main: s.main, project: projectOf(s), doing: s.doing, color: s.color, px: SP[s.sprite],
    ctx: s.ctx, ctxOf: s.ctxWindow, compactions: (s.compactions || []).map(c => ({ at: c.atLabel, from: c.fromLabel })),
    voice: s.voice, voiceName: s.voiceName, worked: s.minutes, tokens: s.tokens && s.tokens.output, chats: s.chats, files: s.filesWritten || null,
    model: s.model, audit: s.audit && (s.audit.complete != null || s.audit.clean != null) ? { done: s.audit.complete == null ? null : s.audit.complete / 100, clean: s.audit.clean == null ? null : s.audit.clean / 100 } : null,
    speaking: S.calendar.speaking === s.name,
  }));

  // Past days: the calendar lists who worked that day; rebuild their rows from the roster (closed, no live numbers).
  const byDay = {};
  S.calendar.last7.forEach(d => {
    if (d.date === S.day || !d.names) return;
    byDay[d.date] = d.names.map(n => { const a = byName[n] || { name: n.split(' ')[0], ver: n.split(' ')[1] }; return { name: a.name, ver: a.ver, open: false, color: a.color || '#6E86A0', px: a.px, project: a.project || '', ctx: null }; });
  });
  const dayStats = {};
  S.calendar.last7.forEach(d => { dayStats[d.date] = d; });

  const st = S.settings;
  window.MODEL = {
    today: S.day, taken: 'snapshot ' + S.takenAt.slice(11, 16),
    groups: S.groups.map(g => ({ name: g.name, count: g.count ?? (g.showing ? '–' : g.savedTabs ?? '–'), showing: g.name === S.groupsCurrent })),
    stats: { sessions: S.stats.sessions, worked: S.stats.minutes, tokens: S.stats.tokensOutput },
    days: S.calendar.daysWithFile, byDay, dayStats,
    sessions,
    dictation: {
      days: S.dictations.map(d => ({ day: d.date === S.day ? 'Today' : new Date(d.date + 'T12:00:00').toLocaleDateString('en', { weekday: 'long', month: 'short', day: 'numeric' }), items: d.items.map(i => ({ t: i.t, text: i.text, audio: i.audio })) })),
      shortcut: st.shortcut.slice(), mic: st.mic, micShort: st.micShort, mics: st.mics, micOk: st.micState !== 'error',
      language: st.language, languages: LANGS,
    },
    voices: S.voices.map(v => ({ name: v.name, tag: v.tag, level: v.level ?? 1, usedBy: v.agents || [], sample: !!v.preview })),
    roster: S.roster.columns.map(c => ({ name: c.name, agents: (c.agents || []).map(a => a.id) })),
    agents,
  };
})();
