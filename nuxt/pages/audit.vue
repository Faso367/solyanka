<script setup lang="ts">
import type { GeoAuditReport } from '~/types'
import { Brain, Globe } from 'lucide-vue-next'

const url = ref('')
const isAnalyzing = ref(false)
const report = ref<GeoAuditReport | null>(null)
const activeTab = ref('GEO')

async function runAudit() {
  if (!url.value || isAnalyzing.value) return

  isAnalyzing.value = true
  report.value = null

  try {
    const { data, error } = await useFetch('/api/audit', {
      method: 'POST',
      body: { url: url.value }
    })

    if (error.value) {
      report.value = {
        geo: { score: 0, findings: [], missing: [] },
        seo: { score: 0, findings: [], missing: [] },
        text: { score: 0, flesch_index: 0, gunning_index: 0, water_percentage: 0, spam_percentage: 0, findings: [], missing: [] },
        timestamp: new Date().toISOString(),
        errorMessage: error.value.statusMessage || 'Ошибка анализа'
      }
    } else {
      report.value = data.value as GeoAuditReport
    }
  } catch (e) {
    console.error(e)
  } finally {
    isAnalyzing.value = false
  }
}
</script>

<template>
  <div class="max-w-6xl mx-auto space-y-8">
    <div class="bg-white p-8 rounded-2xl border border-[#E5E7EB] shadow-sm">
      <h1 class="text-3xl font-bold mb-2">Deep Content Audit</h1>
      <p class="text-gray-600 mb-8">Введите URL любой страницы для проведения комплексного анализа GEO, SEO и качества текста.</p>

      <div class="flex gap-4">
        <div class="flex-grow relative">
          <div class="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-gray-400">
            <Globe :size="20" />
          </div>
          <input
            v-model="url"
            type="url"
            placeholder="https://example.com/product"
            class="block w-full pl-12 pr-4 py-4 bg-[#F6F7F9] border border-[#E5E7EB] rounded-xl focus:ring-2 focus:ring-[#C8102E] focus:border-transparent outline-none transition-all"
            @keyup.enter="runAudit"
          />
        </div>
        <button
          @click="runAudit"
          :disabled="isAnalyzing || !url"
          class="px-8 py-4 bg-[#C8102E] text-white rounded-xl font-bold hover:bg-[#A60D26] disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center gap-3"
        >
          <Brain v-if="!isAnalyzing" :size="20" />
          <div v-else class="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent"></div>
          {{ isAnalyzing ? 'Анализируем...' : 'Запустить аудит' }}
        </button>
      </div>
    </div>

    <!-- Results -->
    <div v-if="report" class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      <div v-if="report.errorMessage" class="col-span-3 p-6 bg-red-50 text-red-600 rounded-xl border border-red-100 text-center">
        {{ report.errorMessage }}
      </div>

      <template v-else>
        <!-- GEO -->
        <div class="bg-white p-8 rounded-2xl border border-[#E5E7EB] shadow-sm">
          <div class="flex justify-between items-start mb-6">
            <h2 class="font-bold text-xl uppercase tracking-wider text-gray-400">GEO Audit</h2>
            <div class="text-4xl font-black text-[#C8102E]">{{ report.geo.score }}%</div>
          </div>
          <div class="space-y-6">
            <div class="space-y-3">
              <div class="font-bold text-xs text-gray-400">АНАЛИЗ:</div>
              <ul class="space-y-2">
                <li v-for="f in report.geo.findings" :key="f" class="text-sm flex gap-2">
                  <span class="text-green-600">✅</span> {{ f }}
                </li>
              </ul>
            </div>
            <div v-if="report.geo.missing.length" class="space-y-3">
              <div class="font-bold text-xs text-red-600">ОТСУТСТВУЕТ:</div>
              <ul class="space-y-2">
                <li v-for="m in report.geo.missing" :key="m" class="text-sm flex gap-2 text-gray-600">
                  <span class="text-red-600">❌</span> {{ m }}
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- SEO -->
        <div class="bg-white p-8 rounded-2xl border border-[#E5E7EB] shadow-sm">
          <div class="flex justify-between items-start mb-6">
            <h2 class="font-bold text-xl uppercase tracking-wider text-gray-400">SEO Audit</h2>
            <div class="text-4xl font-black text-[#C8102E]">{{ report.seo.score }}%</div>
          </div>
          <div class="space-y-6">
            <div class="space-y-3">
              <div class="font-bold text-xs text-gray-400">АНАЛИЗ:</div>
              <ul class="space-y-2">
                <li v-for="f in report.seo.findings" :key="f" class="text-sm flex gap-2">
                  <span class="text-green-600">✅</span> {{ f }}
                </li>
              </ul>
            </div>
            <div v-if="report.seo.missing.length" class="space-y-3">
              <div class="font-bold text-xs text-red-600">ОТСУТСТВУЕТ:</div>
              <ul class="space-y-2">
                <li v-for="m in report.seo.missing" :key="m" class="text-sm flex gap-2 text-gray-600">
                  <span class="text-red-600">❌</span> {{ m }}
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- TEXT -->
        <div class="bg-white p-8 rounded-2xl border border-[#E5E7EB] shadow-sm">
          <div class="flex justify-between items-start mb-6">
            <h2 class="font-bold text-xl uppercase tracking-wider text-gray-400">Text Quality</h2>
            <div class="text-4xl font-black text-[#C8102E]">{{ report.text.score }}%</div>
          </div>
          <div class="space-y-8">
            <div class="grid grid-cols-2 gap-4">
              <div class="bg-[#F6F7F9] p-4 rounded-xl text-center">
                <div class="text-[10px] text-gray-400 uppercase mb-1 font-bold">Флеш</div>
                <div class="text-lg font-black">{{ report.text.flesch_index }}</div>
              </div>
              <div class="bg-[#F6F7F9] p-4 rounded-xl text-center">
                <div class="text-[10px] text-gray-400 uppercase mb-1 font-bold">Ганнинг</div>
                <div class="text-lg font-black">{{ report.text.gunning_index }}</div>
              </div>
              <div class="bg-[#F6F7F9] p-4 rounded-xl text-center">
                <div class="text-[10px] text-gray-400 uppercase mb-1 font-bold">Вода</div>
                <div class="text-lg font-black">{{ report.text.water_percentage }}%</div>
              </div>
              <div class="bg-[#F6F7F9] p-4 rounded-xl text-center">
                <div class="text-[10px] text-gray-400 uppercase mb-1 font-bold">Спам</div>
                <div class="text-lg font-black">{{ report.text.spam_percentage }}%</div>
              </div>
            </div>
            <div class="space-y-3">
              <div class="font-bold text-xs text-gray-400">АНАЛИЗ СТИЛЯ:</div>
              <ul class="space-y-2">
                <li v-for="f in report.text.findings" :key="f" class="text-sm flex gap-2">
                  <span class="text-blue-600">📝</span> {{ f }}
                </li>
              </ul>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>
