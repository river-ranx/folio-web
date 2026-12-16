// 站点脚本（所有页面共用）。文案不在这里：每种语言是各自独立的静态页面，由 scripts/build.py 生成。
// 首屏前必须完成的两件事（深色类、首页语言跳转）在每个页面 <head> 的内联脚本里，这里只放交互。

// ===== file:// 本地预览 =====
// file:// 没有「目录默认首页」，目录式站内链接（./、../zh/、ai-agents/#x）要补 index.html；线上 URL 保持目录式不变
if (location.protocol === 'file:') {
  document.querySelectorAll('a[href]').forEach((a) => {
    const m = a.getAttribute('href').match(/^([^:#?]*\/)(#.*)?$/);
    if (m) a.setAttribute('href', m[1] + 'index.html' + (m[2] || ''));
  });
}

// ===== Language switcher =====
// 菜单里是指向各语言页面的普通链接（爬虫能跟）；点击时记下选择，首页下次就按这个选择跳转
function toggleLangMenu(e) {
  e.stopPropagation();
  const el = document.getElementById('langSwitch');
  const trigger = el.querySelector('.lang-trigger');
  const isOpen = el.classList.toggle('open');
  trigger.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
}

function closeLangMenu() {
  const el = document.getElementById('langSwitch');
  if (!el) return;
  el.classList.remove('open');
  const trigger = el.querySelector('.lang-trigger');
  if (trigger) trigger.setAttribute('aria-expanded', 'false');
}

document.addEventListener('click', (e) => {
  const link = e.target.closest('#langMenu a[data-lang]');
  if (link) {
    try { localStorage.setItem('lang', link.dataset.lang); } catch (_) {}
    return;
  }
  const sw = document.getElementById('langSwitch');
  if (sw && !sw.contains(e.target)) closeLangMenu();
});

// ===== Loading transitions =====
window.addEventListener('load', () => {
  requestAnimationFrame(() => {
    document.body.classList.remove('loading');
    const heroContent = document.getElementById('heroContent');
    if (heroContent) setTimeout(() => heroContent.classList.add('loaded'), 80);
  });
});

// ===== Theme =====
function updateThemeColor(isDark) {
  document.querySelectorAll('meta[name="theme-color"]').forEach(m => m.remove());
  const meta = document.createElement('meta');
  meta.name = 'theme-color';
  meta.content = isDark ? '#0B0907' : '#FBF6EE';
  document.head.appendChild(meta);
}

// 默认浅色；仅当用户手动切到深色并记在 localStorage 时才用深色（.dark 类由 <head> 内联脚本在首屏前加上）
updateThemeColor(document.documentElement.classList.contains('dark'));

function toggleTheme() {
  document.documentElement.classList.toggle('dark');
  const isDark = document.documentElement.classList.contains('dark');
  try { localStorage.setItem('theme', isDark ? 'dark' : 'light'); } catch (_) {}
  updateThemeColor(isDark);
}

// ===== Navbar scrolled + hero parallax =====
const navbar = document.querySelector('.navbar');
// 首屏撕纸/卡片视差（仅首页有 .hero）：只写一个 CSS 变量，位移全由 CSS 的 calc 决定；rAF 合并，尊重 reduced-motion
const heroEl = document.querySelector('.hero');
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let parallaxQueued = false;
function updateParallax() {
  parallaxQueued = false;
  heroEl.style.setProperty('--py', Math.min(window.scrollY, 2400));
}
window.addEventListener('scroll', () => {
  if (window.scrollY > 12) navbar.classList.add('scrolled');
  else navbar.classList.remove('scrolled');
  if (heroEl && !reduceMotion && !parallaxQueued) {
    parallaxQueued = true;
    requestAnimationFrame(updateParallax);
  }
}, { passive: true });

// ===== Mobile menu =====
function toggleMobileMenu() {
  document.querySelector('.mobile-toggle').classList.toggle('open');
  document.getElementById('mobileMenu').classList.toggle('open');
}

function closeMobileMenu() {
  document.querySelector('.mobile-toggle').classList.remove('open');
  document.getElementById('mobileMenu').classList.remove('open');
}

// ===== Scroll reveal =====
const revealObserver = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
      revealObserver.unobserve(entry.target);
    }
  });
}, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });

document.querySelectorAll('.reveal').forEach(el => revealObserver.observe(el));

// ===== FAQ accordion =====
function toggleFaq(button) {
  const item = button.parentElement;
  const wasOpen = item.classList.contains('open');
  document.querySelectorAll('.faq-item.open').forEach(el => {
    el.classList.remove('open');
    el.querySelector('.faq-q').setAttribute('aria-expanded', 'false');
  });
  if (!wasOpen) {
    item.classList.add('open');
    button.setAttribute('aria-expanded', 'true');
  }
}
