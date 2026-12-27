// BERNARDO NA LUA (9:16): a cartoon parody of the 1969 Moon landing. Single source of truth for sound and picture.
(function () {
  const node = typeof require !== 'undefined';
  const U = node ? require('./engine/util') : globalThis.U;
  const MU = node ? require('./engine/music') : globalThis.MUSIC;
  const { m, makeClock, makeChords } = MU;
  const FPS = 30, FORMAT = '9:16';
  const [W, H] = U.formatSize(FORMAT);
  const SAFE = U.safeArea(W, H);
  const clock = makeClock({ bpm: 116, offset: 0.3 });
  const { T, BEAT } = clock;
  const DURATION = T(18, 2);
  const ev = { land: T(2), boot: T(4), scratch: T(5), reveal: T(6), ask: T(8), bigode: T(9), gym: T(10), flag: T(12), dance: T(14), photo: T(16) };
  const S = { descent: [0, T(2)], landed: [T(2), T(4)], boot: [T(4), T(6)], reveal: [T(6), T(8)], breathe: [T(8), T(10)], gym: [T(10), T(12)], flag: [T(12), T(14)], dance: [T(14), T(16)], paper: [T(16), DURATION] };
  const { chords, chordAt } = makeChords(clock, {
    C: { notes: ['E4', 'G4', 'C5'], bass: 'C2' }, G: { notes: ['D4', 'G4', 'B4'], bass: 'G1' }, F: { notes: ['F4', 'A4', 'C5'], bass: 'F1' },
    Am: { notes: ['E4', 'A4', 'C5'], bass: 'A1' }, D: { notes: ['D4', 'F#4', 'A4'], bass: 'D2' },
  }, [[0, 0, 4, 'C'], [1, 0, 4, 'F'], [2, 0, 4, 'C'], [3, 0, 4, 'D'], [4, 0, 4, 'G'],
    ...[6, 7, 8, 9, 10, 11, 12, 13, 14, 15].map((b, i) => [b, 0, 4, ['C', 'Am', 'F', 'G'][i % 4]]), [16, 0, 4, 'C'], [17, 0, 4, 'C']]);
  // speech bubbles; the "voices" are cartoon babble, one blip per syllable
  const lines = [
    { t: T(2, 1.5), end: T(4), who: 'astro', text: ['Um pequeno passo', 'para o homem...'], syl: 10 },
    { t: T(6, 1), end: T(8), who: 'hero', text: ['Bom dia.', 'Chegaram tarde.'], syl: 6 },
    { t: T(8, 0.25), end: T(9), who: 'astro', text: ['Mas como é', 'que respiras?!'], syl: 7 },
    { t: T(9, 1), end: T(10), who: 'hero', text: ['Pelo bigode.'], syl: 5 },
    { t: T(10, 1), end: T(12), who: 'hero', text: ['Aqui até a segunda-feira', 'é leve.'], syl: 11 },
    { t: T(12, 2.5), end: T(14), who: 'hero', text: ['Desculpa, este lugar', 'já está reservado.'], syl: 12 },
  ];
  const rng = U.mulberry32(69);
  for (const l of lines) l.blips = Array.from({ length: l.syl }, (_, i) => ({ t: l.t + 0.08 + i * 0.125, dur: 0.1, k: Math.floor(rng() * 5), v: Math.floor(rng() * 4) }));
  const lifts = Array.from({ length: 4 }, (_, i) => T(10, i * 2)); // the dumbbell goes up
  const markers = {
    land: { t: ev.land, sync: 'av' }, scratch: { t: ev.scratch, sync: 'av' }, reveal: { t: ev.reveal, sync: 'av' },
    bigode: T(9, 2), gym: T(10, 2), flag: T(12, 3), dance: T(14, 2), photo: { t: ev.photo, sync: 'av' }, end: T(17, 2),
  };
  const SCORE = { FPS, FORMAT, W, H, SAFE, DURATION, clock, T, BEAT, S, m, chords, chordAt, ev, lines, lifts, markers };
  if (node) module.exports = SCORE; else globalThis.SCORE = SCORE;
})();
