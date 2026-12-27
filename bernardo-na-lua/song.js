// All sound is synthesized from the events in score.js.   node song.js
const path = require('path');
const { SR, Bus, reverb } = require('./engine/audio/dsp');
const I = require('./engine/audio/instruments');
const MIX = require('./engine/audio/mix');
const Genre = require('./engine/audio/genres');
const sc = require('./score');
const { T, BEAT, DURATION, m, ev, clock, chordAt } = sc;
const N = Math.ceil(DURATION * SR), bus = () => new Bus(N);
const drums = bus(), bass = bus(), pad = bus(), keys = bus(), brass = bus(), voice = bus(), fx = bus(), verb = bus();
const br = (n, t, d, g, o = {}) => { const { L, R } = I.brassNote(m(n), d, { bright: 0.9, seed: m(n), ...o }); brass.addStereo(L, R, t, g); verb.addStereo(L, R, t, g * 0.6); };

// ---- solemn space music ----
for (const c of sc.chords.filter((q) => q.bar < 5)) for (const n of c.notes) { const { L, R } = I.strings(n, c.t1 - c.t0, { attack: 0.3, release: 0.3, seed: n }); pad.addStereo(L, R, c.t0, 0.08); }
[['C4', 0, 0, 2], ['G4', 0, 2, 2], ['A4', 1, 0, 1.5], ['G4', 1, 1.5, 0.5], ['F4', 1, 2, 1], ['C5', 2, 0, 3], ['B4', 3, 0, 1], ['A4', 3, 1, 1], ['F#4', 3, 2, 2]].forEach(([n, b, q, d]) => br(n, T(b, q), d * BEAT * 0.95, 0.12));
fx.addMono(I.noiseSweep(ev.land - 0.35, 900, 160, { q: 0.7, pink: true, shape: (x) => 0.4 + 0.6 * x }), 0.05, 0.16); // descent engine
fx.addMono(I.thud(60, 0.4), ev.land, 1); fx.addMono(I.subBoom(1, 80, 35), ev.land, 0.6); drums.addMono(I.crash(3), ev.land, 0.22);
for (let i = 0; i < 4; i++) fx.addMono(I.woodTick(0.8), T(2, 1 + i), 0.16); // ladder rungs
// the boot comes down: a timpani roll that stops an 8th early
for (let i = 0; i < 24; i++) drums.addMono(I.timpani(m('G2'), { decay: 0.3 }), ev.boot + (i / 24) * 3.4 * BEAT, 0.05 + i * 0.008);
fx.addMono(I.scratch(0.4), ev.scratch, 0.95); fx.addMono(I.thwack(), ev.scratch, 0.4);
fx.addMono(I.pop(1), T(5, 1.5), 0.35); fx.addMono(I.pop(1.3), T(5, 2.5), 0.4);

// ---- he is already there: the groove ----
Genre.play('afrobeats', { clock, from: 6, to: 16, chordAt, buses: { drums, bass, pad, keys }, fill: [9, 13] });
drums.addMono(I.crash(5), ev.reveal, 0.4); fx.addMono(I.subBoom(0.8, 90, 40), ev.reveal, 0.5);
for (const b of [6, 10, 14]) { drums.addMono(I.crash(b), T(b), 0.2); for (const n of ['C4', 'E4', 'G4']) for (const q of [0, 0.75, 1.5]) br(n, T(b, q), 0.16, 0.08, { stab: true }); }
const hook = [['G5', 0], ['E5', 0.75], ['G5', 1.5], ['A5', 2], ['G5', 3], ['E5', 0, 1], ['C5', 0.75, 1], ['D5', 1.5, 1], ['E5', 2, 1]];
for (const b of [6, 10, 14]) for (const [n, q, k = 0] of hook) { const x = I.marimba(m(n), { decay: 0.4 }); keys.addMono(x, T(b + k, q), 0.26); verb.addMono(x, T(b + k, q), 0.08); }
sc.lifts.forEach((t) => { fx.addMono(I.noiseSweep(0.3, 300, 1600, { q: 1, pink: true, shape: (x) => Math.sin(Math.PI * x) }), t, 0.2); fx.addMono(I.bell(m('C6') * 14, 0.25, 2, 1.4), t + 0.28, 0.12); });
fx.addMono(I.boing(), T(9, 0.5), 0.35);
fx.addMono(I.bwomp(), T(13, 3), 0.3);
// ---- photo + newspaper ----
fx.addMono(I.tvClick(), ev.photo, 0.5); drums.addMono(I.snare({ tone: 0.5, snap: 1, decay: 0.12 }), ev.photo, 1.2); drums.addMono(I.kick({ punch: 1.3 }), ev.photo, 1.1); fx.addMono(I.thwack(), ev.photo, 0.3); drums.addMono(I.crash(8), ev.photo, 0.35);
for (const [n, g] of [['C4', 0.1], ['E4', 0.1], ['G4', 0.1], ['C5', 0.12]]) br(n, ev.photo, 1.4, g);
fx.addMono(I.thud(80, 0.3), T(17), 0.7);
[['G5', 0], ['A5', 0.5], ['G5', 1], ['C6', 2]].forEach(([n, q]) => keys.addMono(I.marimba(m(n), { decay: 0.6 }), T(17, q), 0.3));

// ---- babble ----
const scale = [0, 2, 4, 7, 9], syls = ['a', 'o', 'e', 'u'];
for (const l of sc.lines) for (const b of l.blips) {
  const hero = l.who === 'hero';
  voice.addMono(I.voice(m(hero ? 'D3' : 'A3') + scale[b.k], b.dur + (hero ? 0.03 : 0), { syl: syls[b.v], type: hero ? 'tenor' : 'alto', seed: b.k + 3, vib: 0, breath: 0.1 }), b.t, hero ? 1.5 : 0.45, hero ? -0.1 : 0.15);
}
for (const l of sc.lines.filter((q) => q.who === 'astro')) voice.addMono(I.pulse(m('C#7'), 0.1, { duty: 0.5 }), l.t - 0.08, 0.05); // radio beep

const music = [drums, bass, pad, keys, brass];
const room = reverb(verb, { room: 0.8, damp: 0.35 });
for (const b of [...music, room]) MIX.gate(b, ev.scratch, ev.reveal - 0.01, 0.005); // silence after the scratch
for (const b of [...music, room]) MIX.gate(b, ev.photo - BEAT / 2, ev.photo - 0.002, 0.005); // a held breath before the flash
MIX.duck(music, voice, { depth: 0.45 });
const mix = MIX.mixdown({ drums, bass, pad, keys, brass, voice, fx, verb: room }, { drums: 1, bass: 0.8, pad: 1.3, keys: 1.1, brass: 1.6, voice: 1.5, fx: 1, verb: 0.4 }, { stemDir: process.env.STEMS ? path.join(__dirname, 'out') : null });
MIX.highpass(mix, 28); MIX.fadeOut(mix, DURATION - 0.8, DURATION);
const res = MIX.master(mix, 0.8, undefined, { lufs: -14 });
MIX.writeWav(path.join(__dirname, 'out', 'music.wav'), mix);
console.log('out/music.wav', DURATION.toFixed(1) + 's', res.lufs.toFixed(1), 'LUFS');
