/**
 * Motion for the portfolio. One clock (GSAP's ticker), one ease family, and
 * one verb: things tune in. A signal rolls through the frame, the picture
 * stretches, then locks.
 */
import { gsap } from 'gsap';

export const ease = { lock: 'expo.out', roll: 'power2.inOut' } as const;

export function reducedMotion() {
  return typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Tune a screen to a new signal: the roll bar sweeps down, a burst of static
 * fades, the picture settles from a slight vertical stretch and the on-screen
 * channel label flashes in.
 */
export function tune(screen: HTMLElement | null | undefined) {
  if (!screen) return;
  const roll = screen.querySelector<HTMLElement>('[data-roll]');
  const noise = screen.querySelector<HTMLElement>('[data-noise]');
  const picture = screen.querySelector<HTMLElement>('[data-picture]');
  const osd = screen.querySelectorAll<HTMLElement>('[data-osd-flash]');
  if (reducedMotion()) {
    gsap.set(osd, { autoAlpha: 1 });
    return;
  }
  const tl = gsap.timeline({ defaults: { ease: ease.lock } });
  if (roll) tl.fromTo(roll, { yPercent: -120, autoAlpha: 1 }, { yPercent: 620, duration: 0.55, ease: ease.roll }, 0).set(roll, { autoAlpha: 0 });
  if (noise) tl.fromTo(noise, { autoAlpha: 0.55 }, { autoAlpha: 0, duration: 0.5 }, 0);
  if (picture) tl.fromTo(picture, { scaleY: 1.06, scaleX: 0.985 }, { scaleY: 1, scaleX: 1, duration: 0.7 }, 0);
  if (osd.length) tl.fromTo(osd, { autoAlpha: 0, x: -6 }, { autoAlpha: 1, x: 0, duration: 0.35, stagger: 0.04 }, 0.08);
  return tl;
}

/** Display titles arrive stretched wide and lock to their condensed cut. */
export function lockTitle(el: HTMLElement | null | undefined, delay = 0) {
  if (!el || reducedMotion()) return;
  gsap.fromTo(
    el,
    { scaleX: 1.28, autoAlpha: 0, transformOrigin: '0% 100%' },
    { scaleX: 1, autoAlpha: 1, duration: 0.8, delay, ease: ease.lock },
  );
}

/** Svelte action: tune once when the element first scrolls into view. */
export function tuneOnView(node: HTMLElement) {
  if (reducedMotion() || typeof IntersectionObserver === 'undefined') return;
  const items = node.querySelectorAll<HTMLElement>('[data-reveal]');
  const targets = items.length ? items : [node];
  gsap.set(targets, { autoAlpha: 0, y: 18 });
  const io = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        io.disconnect();
        gsap.to(targets, { autoAlpha: 1, y: 0, duration: 0.7, stagger: 0.05, ease: ease.lock });
      }
    },
    { rootMargin: '0px 0px -12% 0px' },
  );
  io.observe(node);
  return {
    destroy() {
      io.disconnect();
      gsap.set(targets, { clearProps: 'all' });
    },
  };
}

/** Page change: the picture collapses to a line, then the next one opens from it. */
export function channelOut(curtain: HTMLElement | null) {
  return new Promise<void>((resolve) => {
    if (!curtain || reducedMotion()) return resolve();
    const sheet = curtain.querySelector('[data-sheet]');
    const line = curtain.querySelector('[data-line]');
    gsap
      .timeline({ onComplete: resolve })
      .set(curtain, { autoAlpha: 1 })
      .fromTo(sheet, { scaleY: 0 }, { scaleY: 1, duration: 0.32, ease: 'expo.in' }, 0)
      .fromTo(line, { scaleX: 0, autoAlpha: 1 }, { scaleX: 1, duration: 0.24, ease: ease.lock }, 0.12);
  });
}

export function channelIn(curtain: HTMLElement | null) {
  if (!curtain) return;
  if (reducedMotion()) {
    gsap.set(curtain, { autoAlpha: 0 });
    return;
  }
  const sheet = curtain.querySelector('[data-sheet]');
  const line = curtain.querySelector('[data-line]');
  gsap
    .timeline()
    .to(line, { scaleX: 0, autoAlpha: 0, duration: 0.3, ease: ease.lock }, 0)
    .to(sheet, { scaleY: 0, duration: 0.55, ease: ease.lock }, 0.05)
    .set(curtain, { autoAlpha: 0 });
}
