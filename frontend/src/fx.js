// Ҳаракати 3D: корт ба тарафи ангушт ё муш хам мешавад
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const tilt = {
  onPointerMove(e) {
    if (calm()) return;
    const el = e.currentTarget, r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
    el.style.setProperty('--ry', `${(x * 14).toFixed(1)}deg`);
    el.style.setProperty('--rx', `${(-y * 14).toFixed(1)}deg`);
  },
  onPointerLeave(e) { e.currentTarget.style.removeProperty('--rx'); e.currentTarget.style.removeProperty('--ry'); },
};
// хӯрок ба сабад "мепарад"
export function fly(from) {
  if (calm()) return;
  const pic = from.closest('.dish')?.querySelector('.pic');
  if (!pic) return;
  const r = pic.getBoundingClientRect(), ghost = pic.cloneNode(true);
  ghost.classList.add('ghost');
  Object.assign(ghost.style, { left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px' });
  document.body.append(ghost);
  const dx = innerWidth / 2 - (r.left + r.width / 2), dy = innerHeight - 40 - (r.top + r.height / 2);
  ghost.animate([{ transform: 'none', opacity: 1 }, { transform: `translate(${dx}px,${dy}px) scale(.12) rotateY(360deg)`, opacity: .3 }],
    { duration: 650, easing: 'cubic-bezier(.5,-0.2,.7,1)' }).onfinish = () => ghost.remove();
}
