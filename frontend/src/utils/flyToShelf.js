// 加入书架时的“飞书”动效：把封面克隆体飞向侧栏「我的书架」。
// 可被系统「减少动态效果」关闭（prefers-reduced-motion）。

export function prefersReducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia
    ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
    : false
}

export function createFlyHandle(sourceEl) {
  if (!sourceEl || prefersReducedMotion()) return null
  const rect = sourceEl.getBoundingClientRect()
  if (!rect.width || !rect.height) return null
  let clone
  try {
    clone = sourceEl.cloneNode(true)
  } catch {
    return null
  }
  if (!clone) return null
  clone.removeAttribute('id')
  clone.querySelectorAll('[id]').forEach((n) => n.removeAttribute('id'))
  return { rect, clone }
}

export function flyHandleToShelf(handle, { duration = 250 } = {}) {
  if (!handle || prefersReducedMotion()) return
  const target = document.querySelector('aside a[href="/shelf"]')
  if (!target) return
  const tRect = target.getBoundingClientRect()
  if (!tRect.width || !tRect.height) return

  const { rect, clone } = handle
  const root = clone
  root.style.cssText += [
    'position:fixed',
    `left:${rect.left}px`,
    `top:${rect.top}px`,
    `width:${rect.width}px`,
    `height:${rect.height}px`,
    'margin:0',
    'z-index:80',
    'pointer-events:none',
    'border-radius:6px',
    'overflow:hidden',
    'transform-origin:top left',
    'box-shadow:0 10px 24px rgba(0,0,0,0.28)',
  ].join(';')
  document.body.appendChild(root)

  const dx = tRect.left + tRect.width / 2 - (rect.left + rect.width / 2)
  const dy = tRect.top + tRect.height / 2 - (rect.top + rect.height / 2)
  const scale = Math.max(0.12, Math.min(0.34, (tRect.height * 0.95) / rect.height))

  const cleanup = () => root.remove()
  try {
    if (typeof root.animate !== 'function') {
      cleanup()
      return
    }
    const anim = root.animate(
      [
        { transform: 'translate3d(0, 0, 0) scale(1)', opacity: 1, offset: 0 },
        {
          transform: `translate3d(${dx * 0.55}px, ${dy * 0.5 - 44}px, 0) scale(${(1 + scale) / 2})`,
          opacity: 0.95,
          offset: 0.55,
        },
        { transform: `translate3d(${dx}px, ${dy}px, 0) scale(${scale})`, opacity: 0.12, offset: 1 },
      ],
      { duration, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' },
    )
    anim.finished.catch(() => {}).finally(cleanup)
    setTimeout(cleanup, duration + 220)
  } catch {
    cleanup()
  }
}
