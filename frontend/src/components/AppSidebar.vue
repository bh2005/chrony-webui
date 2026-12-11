<template>
  <aside
    class="flex flex-col bg-ks-700 h-screen flex-shrink-0 transition-all duration-200 overflow-hidden z-40"
    :class="collapsed ? 'w-14' : 'w-[220px]'"
  >
    <!-- Header -->
    <div class="flex items-center gap-2.5 h-14 border-b border-white/10 flex-shrink-0"
      :class="collapsed ? 'justify-center px-2' : 'pl-4 pr-2'">
      <img v-show="!collapsed" src="/logo.svg" alt="" class="w-[30px] h-[30px] flex-shrink-0 rounded-md ring-1 ring-white/20" />
      <div v-show="!collapsed" class="flex-1 leading-tight min-w-0 overflow-hidden">
        <div class="text-white font-bold text-sm tracking-wide whitespace-nowrap">chrony-webui</div>
        <div class="text-white/40 text-[9.5px] tracking-[0.14em] uppercase whitespace-nowrap">NTP Manager</div>
      </div>
      <button @click="collapsed = !collapsed"
        class="p-1.5 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
        :title="collapsed ? 'Aufklappen' : 'Einklappen'">
        <svg class="w-[18px] h-[18px]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/>
        </svg>
      </button>
    </div>

    <!-- Nav -->
    <nav class="flex-1 overflow-y-auto overflow-x-hidden p-2 space-y-px">
      <NavLink v-for="link in visibleLinks" :key="link.to" :link="link" :collapsed="collapsed" />
    </nav>

    <!-- Uhrzeit & Datum -->
    <div class="border-t border-white/10 px-3 py-2 flex-shrink-0">
      <div v-if="!collapsed" class="text-center">
        <div class="text-white font-mono text-lg font-semibold tracking-widest leading-tight">{{ time }}</div>
        <div class="text-white/40 text-[10px] tracking-wide mt-0.5">{{ date }}</div>
      </div>
      <div v-else class="text-center">
        <div class="text-white/60 font-mono text-xs leading-tight">{{ timeShort }}</div>
      </div>
    </div>

    <!-- Bottom: Benutzer + Aktionen -->
    <div class="border-t border-white/10 py-3 flex-shrink-0" :class="collapsed ? 'px-2' : 'pl-3.5 pr-2'">
      <div class="flex items-center gap-0.5" :class="collapsed ? 'flex-col' : ''">
        <button v-if="!collapsed && loggedIn" @click="$emit('open-profile')" class="flex-1 min-w-0 text-left" title="Mein Profil – Passwort ändern">
          <div class="text-white text-[13px] font-medium truncate hover:underline">{{ adminUser }}</div>
          <div class="text-white/40 text-[10px] uppercase tracking-widest truncate">{{ adminRole }} ⚙</div>
        </button>
        <div v-else-if="!collapsed" class="flex-1 min-w-0 text-white/40 text-[10px] uppercase tracking-widest truncate">Gast</div>
        <button v-else-if="loggedIn" @click="$emit('open-profile')" class="flex items-center justify-center w-7 h-7 flex-shrink-0 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors" title="Mein Profil – Passwort ändern">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/>
          </svg>
        </button>

        <button @click="toggleTheme" class="flex items-center justify-center w-7 h-7 flex-shrink-0 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors" :title="isDark ? 'Light Mode' : 'Dark Mode'">
          <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
            <path v-if="isDark" fill-rule="evenodd" clip-rule="evenodd"
              d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
            <path v-else d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
          </svg>
        </button>
        <button @click="$emit('toggle-help')" class="flex items-center justify-center w-7 h-7 flex-shrink-0 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors font-bold text-[15px]" title="Hilfe (F1)">?</button>
        <button v-if="loggedIn" @click="doLogout" class="flex items-center justify-center w-7 h-7 flex-shrink-0 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors" title="Abmelden">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/>
          </svg>
        </button>
        <router-link v-else to="/login" class="flex items-center justify-center w-7 h-7 flex-shrink-0 rounded-md text-white/50 hover:text-white hover:bg-white/10 transition-colors" title="Anmelden">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
              d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h7a3 3 0 013 3v1"/>
          </svg>
        </router-link>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { prefersDark } from '../theme.js'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import NavLink from './SidebarNavLink.vue'
import { api, clearToken, isLoggedIn, isAdmin, getUser } from '../api.js'

defineEmits(['open-profile', 'toggle-help'])
const router    = useRouter()
const collapsed = ref(false)
const isDark    = ref(false)
const loggedIn  = ref(isLoggedIn())
const adminUser = ref(getUser().username || '')
const adminRole = ref(getUser().role || '')
const time      = ref('')
const date      = ref('')
const timeShort = ref('')

const IC = {
  clock:  'M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z',
  cog:    'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065zM15 12a3 3 0 11-6 0 3 3 0 016 0z',
  users:  'M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z',
  lock:   'M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z',
  help:   'M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z',
  access: 'M9 3v2m6-2v2M9 19v2m6-2v2M3 9h2m-2 6h2m14-6h2m-2 6h2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z',
}

const allLinks = [
  { to: '/dashboard', label: 'Status',       icon: IC.clock, authRequired: false, desc: 'Zustand von chrony, Zeitquellen und Verlauf' },
  { to: '/access',    label: 'Zugriffe',      icon: IC.access, authRequired: true, desc: 'Clients, die diesen NTP-Server abfragen, und WebUI-Zugriffe' },
  { to: '/config',    label: 'Konfiguration', icon: IC.cog,   authRequired: true, desc: 'Zeitquellen, erlaubte Netze, Dienst und Zertifikat' },
  { to: '/users',     label: 'Benutzer',      icon: IC.users, authRequired: true, adminOnly: true, desc: 'Benutzer, Rollen und Active-Directory-Anbindung' },
]

const visibleLinks = computed(() =>
  allLinks.filter(l => (!l.authRequired || loggedIn.value) && (!l.adminOnly || isAdmin()))
)

function updateClock() {
  const now = new Date()
  time.value      = now.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  timeShort.value = now.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
  date.value      = now.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })
}

function toggleTheme() {
  isDark.value = !isDark.value
  localStorage.setItem('chrony_theme', isDark.value ? 'dark' : 'light')
  window.dispatchEvent(new Event('storage'))
}

async function doLogout() {
  try { await api.logout() } catch {}
  clearToken()
  loggedIn.value = false
  router.push('/dashboard')
}

let clockTimer
onMounted(() => {
  isDark.value = prefersDark()
  loggedIn.value = isLoggedIn()
  updateClock()
  clockTimer = setInterval(updateClock, 1000)

  // Auth-Status aktualisieren wenn sich localStorage ändert
  window.addEventListener('storage', () => { loggedIn.value = isLoggedIn() })
})
onUnmounted(() => clearInterval(clockTimer))
</script>
