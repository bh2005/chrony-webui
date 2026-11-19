<template>
  <div class="max-w-5xl space-y-5">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <div>
        <h1 class="text-xl font-bold text-slate-800 dark:text-slate-100">Handbuch</h1>
        <p class="text-xs text-slate-400 dark:text-slate-500 mt-0.5">Ausführliche Referenz &middot; Hilfe zur aktuellen Seite mit <kbd class="font-mono bg-slate-100 dark:bg-slate-700 px-1.5 py-0.5 rounded">F1</kbd></p>
      </div>
      <input v-model="query" type="search" placeholder="Im Handbuch suchen…"
        class="w-full sm:w-72 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-2 text-sm text-slate-800 dark:text-slate-100 focus:outline-none focus:border-ks-500 transition-colors" />
    </div>

    <div class="flex gap-5 items-start">
      <!-- Inhaltsverzeichnis -->
      <nav class="hidden md:block w-52 flex-shrink-0 sticky top-0 space-y-0.5">
        <a v-for="s in visible" :key="s.id" :href="'#' + s.id" @click.prevent="go(s.id)"
          class="block text-sm px-3 py-1.5 rounded-lg transition-colors"
          :class="active === s.id ? 'bg-ks-50 dark:bg-ks-900/20 text-ks-700 dark:text-ks-300 font-medium'
                                   : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800'">
          {{ s.title }}
        </a>
      </nav>

      <!-- Inhalt -->
      <div class="flex-1 min-w-0 space-y-4">
        <p v-if="visible.length === 0" class="text-sm text-slate-400 italic">
          Nichts gefunden für „{{ query }}“.
        </p>
        <section v-for="s in visible" :key="s.id" :id="s.id"
          class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm scroll-mt-4">
          <h2 class="text-base font-semibold text-slate-800 dark:text-slate-100 mb-2">{{ s.title }}</h2>
          <div class="help-body text-sm text-slate-600 dark:text-slate-300 space-y-3" v-html="s.html"></div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { helpSections } from '../content/helpContent.js'

const query  = ref('')
const active = ref(helpSections[0].id)

const plain = html => html.replace(/<[^>]+>/g, ' ').replace(/&[a-z]+;/g, ' ').toLowerCase()
const index = helpSections.map(s => ({ ...s, text: (s.title + ' ' + plain(s.html)).toLowerCase() }))

const visible = computed(() => {
  const words = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return helpSections
  return index.filter(s => words.every(w => s.text.includes(w)))
})

function go(id) {
  active.value = id
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

// Aktiven Abschnitt beim Scrollen im <main>-Container hervorheben
let observer
onMounted(() => {
  observer = new IntersectionObserver(entries => {
    const hit = entries.find(e => e.isIntersecting)
    if (hit) active.value = hit.target.id
  }, { rootMargin: '0px 0px -70% 0px' })
  helpSections.forEach(s => { const el = document.getElementById(s.id); if (el) observer.observe(el) })
})
onUnmounted(() => observer?.disconnect())
</script>

<style>
.help-body p      { line-height: 1.55; }
.help-body ul     { list-style: disc; padding-left: 1.25rem; }
.help-body li     { margin: 0.2rem 0; }
.help-body strong { color: inherit; font-weight: 600; }
.help-body code   { font-size: 0.8em; background: rgb(241 245 249 / 0.9); padding: 0.1rem 0.35rem; border-radius: 0.3rem; }
.dark .help-body code { background: rgb(51 65 85 / 0.6); }
.help-table       { width: 100%; border-collapse: collapse; font-size: 0.875rem; }
.help-table th    { text-align: left; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.04em; color: rgb(148 163 184); padding: 0.35rem 0.6rem; border-bottom: 1px solid rgb(226 232 240); }
.help-table td    { padding: 0.4rem 0.6rem; border-bottom: 1px solid rgb(241 245 249); vertical-align: top; }
.dark .help-table th, .dark .help-table td { border-color: rgb(51 65 85); }
.help-qa          { border: 1px solid rgb(226 232 240); border-radius: 0.6rem; padding: 0.55rem 0.9rem; }
.dark .help-qa    { border-color: rgb(51 65 85); }
.help-qa summary  { cursor: pointer; font-weight: 500; color: rgb(51 65 85); }
.dark .help-qa summary { color: rgb(226 232 240); }
.help-qa[open] summary { margin-bottom: 0.4rem; }
</style>
