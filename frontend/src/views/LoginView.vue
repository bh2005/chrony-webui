<template>
  <div :class="{ dark: isDark }">
  <div class="min-h-screen bg-[#e8edf3] dark:bg-slate-900 text-slate-800 dark:text-slate-200 flex items-center justify-center px-4">
    <div class="w-full max-w-[360px]">

      <!-- Login Card -->
      <div class="bg-[#f1f5f9] dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-[10px] shadow-lg px-8 pt-9 pb-7">
        <img src="/logo.svg" alt="" class="w-14 h-14 mb-5 rounded-2xl dark:ring-1 dark:ring-white/10" />
        <h1 class="text-xl font-bold text-ks-700 dark:text-slate-100">chrony-webui</h1>
        <p class="text-slate-500 dark:text-slate-400 text-[13px] mt-0.5 mb-7">NTP Manager – Anmeldung erforderlich</p>

        <form @submit.prevent="submit" class="space-y-4">
          <div>
            <label class="block text-[13px] font-medium text-slate-500 dark:text-slate-400 mb-1">
              Benutzername
            </label>
            <input
              v-model="username"
              type="text"
              autocomplete="username"
              placeholder="admin"
              class="w-full bg-[#e8edf3] dark:bg-slate-700 border border-slate-300 dark:border-slate-600 rounded-[7px] px-3 py-2 text-[13px] text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:border-ks-400 focus:ring-2 focus:ring-ks-400/30 transition-colors"
              :disabled="loading"
            />
          </div>
          <div>
            <label class="block text-[13px] font-medium text-slate-500 dark:text-slate-400 mb-1">
              Passwort
            </label>
            <input
              v-model="password"
              type="password"
              autocomplete="current-password"
              placeholder="••••••••"
              class="w-full bg-[#e8edf3] dark:bg-slate-700 border border-slate-300 dark:border-slate-600 rounded-[7px] px-3 py-2 text-[13px] text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:border-ks-400 focus:ring-2 focus:ring-ks-400/30 transition-colors"
              :disabled="loading"
            />
          </div>

          <div v-if="error" class="text-sm text-red-700 dark:text-red-400 bg-red-100 dark:bg-red-900/20 border border-red-200 dark:border-red-800/40 rounded-lg px-3 py-2">
            {{ error }}
          </div>

          <button
            type="submit"
            :disabled="loading || !username || !password"
            class="w-full bg-ks-500 hover:bg-ks-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium text-sm py-2.5 rounded-lg transition-colors shadow-sm mt-2"
          >
            {{ loading ? 'Anmelden…' : 'Anmelden' }}
          </button>
        </form>
      </div>

      <p class="text-center text-slate-500 dark:text-slate-500 text-xs mt-6">Status-Dashboard ist ohne Login zugänglich</p>
    </div>
  </div>
  </div>
</template>

<script setup>
import { prefersDark } from '../theme.js'
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { api, setToken, setUser } from '../api.js'

const router   = useRouter()
const route    = useRoute()
const username = ref('')
const password = ref('')
const error    = ref('')
const loading  = ref(false)
const isDark   = ref(false)

onMounted(() => {
  isDark.value = prefersDark()
})

async function submit() {
  error.value = ''; loading.value = true
  try {
    const res = await api.login(username.value, password.value)
    setToken(res.token)
    setUser(res.user)
    const redirect = route.query.redirect || '/config'
    router.push(redirect)
  } catch (e) {
    error.value = e.response?.data?.detail || 'Anmeldung fehlgeschlagen'
  } finally {
    loading.value = false
  }
}
</script>
