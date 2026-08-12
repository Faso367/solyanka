<script setup lang="ts">
import { PRODUCTS } from '~/data/mockData'
import type { GeoAuditReport } from '~/types'
import { Heart, BarChart3, Brain } from 'lucide-vue-next'

const route = useRoute()
const productId = route.params.id as string
const product = PRODUCTS.find(p => p.id === productId)

if (!product) {
  throw createError({ statusCode: 404, statusMessage: 'Product not found' })
}

const isAnalyzing = ref(false)
const report = ref<GeoAuditReport | null>(null)
const panelWidth = ref(450)
const isPanelOpen = ref(false)

async function runAnalysis() {
  if (isAnalyzing.value) return

  isAnalyzing.value = true
  isPanelOpen.value = true
  report.value = null

  try {
    const { data, error } = await useFetch('/api/audit', {
      method: 'POST',
      body: {
        url: window.location.href,
        // Передаем также заголовок, чтобы ИИ понимал контекст, если URL не сработает
        title: product.h1
      }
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

const activeTab = ref('GEO')
const images = computed(() => product.images || [product.image_url || 'https://via.placeholder.com/600x600.png?text=No+Image'])
const mainImage = ref(images.value[0])

// Добавляем JSON-LD разметку для товара
useHead({
  script: [
    {
      type: 'application/ld+json',
      children: JSON.stringify({
        '@context': 'https://schema.org/',
        '@type': 'Product',
        name: product.name,
        image: images.value,
        description: product.rich_intro,
        sku: product.id,
        brand: {
          '@type': 'Brand',
          name: product.brand || 'Строевик'
        },
        offers: {
          '@type': 'Offer',
          url: `https://stroyzavod.com/product/${product.id}`,
          priceCurrency: 'RUB',
          price: product.price.value,
          availability: 'https://schema.org/InStock',
          seller: {
            '@type': 'Organization',
            name: 'Строевик'
          }
        },
        additionalProperty: Object.entries(product.specs || {}).map(([name, value]) => ({
          '@type': 'PropertyValue',
          name,
          value
        }))
      })
    }
  ]
})
</script>

<template>
  <div class="flex relative min-h-[calc(100vh-80px)]">
    <!-- Main Content -->
    <div class="flex-grow p-6 overflow-y-auto">
      <nav class="text-xs text-[#6B7280] mb-6">
        Главная / Строительные материалы / {{ product.category }} / {{ product.name }}
      </nav>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-12">
        <!-- Left: Gallery -->
        <div class="flex gap-4">
          <div class="flex flex-col gap-2">
            <button
              v-for="(img, idx) in images.slice(0, 4)"
              :key="idx"
              @click="mainImage = img"
              class="w-16 h-16 border border-[#E5E7EB] rounded-lg overflow-hidden transition-all"
              :class="{ 'border-[#C8102E] ring-1 ring-[#C8102E]': mainImage === img }"
            >
              <img :src="img" class="w-full h-full object-cover" />
            </button>
          </div>
          <div class="flex-grow relative border border-[#E5E7EB] rounded-xl overflow-hidden bg-white h-[500px]">
            <img :src="mainImage" class="w-full h-full object-contain p-4" />
            <div class="absolute top-4 right-4 flex flex-col gap-3">
              <button class="p-2 bg-white rounded-full shadow-md text-gray-400 hover:text-[#C8102E] transition-colors">
                <Heart :size="20" />
              </button>
              <button class="p-2 bg-white rounded-full shadow-md text-gray-400 hover:text-blue-600 transition-colors">
                <BarChart3 :size="20" />
              </button>
            </div>
          </div>
        </div>

        <!-- Right: Info -->
        <div class="flex flex-col">
          <div class="flex justify-between items-start mb-4">
            <h1 class="text-3xl font-extrabold text-gray-900 leading-tight">{{ product.h1 }}</h1>
            <button
              @click="runAnalysis"
              class="flex items-center gap-2 px-4 py-2 bg-white border border-[#C8102E] text-[#C8102E] rounded-full hover:bg-red-50 transition-colors font-bold text-sm"
              title="Запустить ИИ аудит"
            >
              <Brain :size="18" />
              Run AI Audit
            </button>
          </div>

          <div class="text-4xl font-black text-gray-900 mb-8">{{ product.price.value }} ₽</div>

          <div class="flex gap-4 mb-4">
            <div class="px-6 py-4 border border-[#E5E7EB] rounded-xl text-lg font-medium bg-white">
              шт
            </div>
            <button class="flex-grow py-4 bg-[#F9A825] hover:bg-[#F57F17] text-gray-900 font-bold rounded-full transition-colors text-lg uppercase tracking-wide">
              в корзину
            </button>
          </div>

          <div class="flex items-center gap-2 text-sm text-[#6B7280] mb-12">
            <span>вернётся баллами</span>
            <span class="px-2 py-0.5 bg-[#FFF9C4] text-[#F57F17] font-bold rounded-full text-xs">+12</span>
          </div>

          <div class="space-y-4">
            <div class="flex items-center gap-3 text-sm">
              <span class="text-gray-400"><i class="pi pi-home"></i></span>
              <span class="text-blue-800 underline cursor-pointer">сегодня в Тюмени доступно: 40604 шт</span>
            </div>
            <div class="flex items-center gap-3 text-sm">
              <span class="text-gray-400"><i class="pi pi-truck"></i></span>
              <span class="text-gray-800">доставим сегодня от 450 ₽</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Bottom: Details -->
      <div class="mt-16 max-w-4xl">
        <h2 class="text-2xl font-bold mb-6">Описание и характеристики</h2>
        <div class="prose max-w-none text-[#1F2937] leading-relaxed mb-12">
          {{ product.rich_intro }}
        </div>

        <h3 class="text-xl font-bold mb-4">Характеристики</h3>
        <div class="border-t border-[#E5E7EB]">
          <div v-for="(val, key) in product.specs" :key="key" class="grid grid-cols-3 py-4 border-b border-[#E5E7EB]">
            <div class="text-[#6B7280] text-sm">{{ key }}</div>
            <div class="col-span-2 text-gray-900">{{ val }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Analysis Panel -->
    <div
      v-if="isPanelOpen"
      :style="{ width: panelWidth + 'px' }"
      class="fixed right-0 top-16 bottom-0 bg-white shadow-2xl border-l border-[#E5E7EB] z-40 flex flex-col transition-all duration-300"
    >
      <!-- Resizer -->
      <div
        class="absolute left-0 top-0 bottom-0 w-1 cursor-col-resize hover:bg-[#C8102E] transition-colors"
      ></div>

      <div class="flex items-center justify-between p-4 border-b">
        <h2 class="font-bold text-lg">Deep AI Audit</h2>
        <button @click="isPanelOpen = false" class="text-gray-400 hover:text-gray-600">×</button>
      </div>

      <div v-if="isAnalyzing" class="flex-grow flex flex-col items-center justify-center p-8 text-center">
        <div class="animate-spin rounded-full h-12 w-12 border-4 border-[#C8102E] border-t-transparent mb-4"></div>
        <p class="text-gray-600 font-medium">ИИ проводит глубокий аудит...</p>
      </div>

      <div v-else-if="report" class="flex-grow flex flex-col">
        <div v-if="report.errorMessage" class="p-6 text-red-600 text-center">
          {{ report.errorMessage }}
        </div>
        <template v-else>
          <div class="flex border-b">
            <button
              v-for="tab in ['GEO', 'SEO', 'Текст']"
              :key="tab"
              @click="activeTab = tab"
              class="flex-1 py-3 text-sm font-bold transition-colors"
              :class="activeTab === tab ? 'text-[#C8102E] border-b-2 border-[#C8102E]' : 'text-gray-500 hover:text-gray-700'"
            >
              {{ tab }}
            </button>
          </div>

          <div class="flex-grow overflow-y-auto p-6">
            <div v-if="activeTab === 'GEO'" class="space-y-6">
              <div>
                <div class="text-xs text-gray-400 uppercase tracking-wider mb-1">GEO Балл</div>
                <div class="text-5xl font-black text-[#C8102E]">{{ report.geo.score }}%</div>
              </div>
              <div class="space-y-4">
                <div class="font-bold text-sm">АНАЛИЗ:</div>
                <ul class="space-y-2">
                  <li v-for="f in report.geo.findings" :key="f" class="text-sm flex gap-2">
                    <span class="text-green-600">✅</span> {{ f }}
                  </li>
                </ul>
                <template v-if="report.geo.missing.length">
                  <div class="font-bold text-sm text-red-600 mt-6">ЧТО ДОБАВИТЬ:</div>
                  <ul class="space-y-2">
                    <li v-for="m in report.geo.missing" :key="m" class="text-sm flex gap-2">
                      <span class="text-red-600">❌</span> {{ m }}
                    </li>
                  </ul>
                </template>
              </div>
            </div>

            <div v-if="activeTab === 'SEO'" class="space-y-6">
              <div>
                <div class="text-xs text-gray-400 uppercase tracking-wider mb-1">SEO Балл</div>
                <div class="text-5xl font-black text-[#C8102E]">{{ report.seo.score }}%</div>
              </div>
              <div class="space-y-4">
                <div class="font-bold text-sm">АНАЛИЗ:</div>
                <ul class="space-y-2">
                  <li v-for="f in report.seo.findings" :key="f" class="text-sm flex gap-2">
                    <span class="text-green-600">✅</span> {{ f }}
                  </li>
                </ul>
                <template v-if="report.seo.missing.length">
                  <div class="font-bold text-sm text-red-600 mt-6">ЧТО ДОБАВИТЬ:</div>
                  <ul class="space-y-2">
                    <li v-for="m in report.seo.missing" :key="m" class="text-sm flex gap-2">
                      <span class="text-red-600">❌</span> {{ m }}
                    </li>
                  </ul>
                </template>
              </div>
            </div>

            <div v-if="activeTab === 'Текст'" class="space-y-6">
              <div>
                <div class="text-xs text-gray-400 uppercase tracking-wider mb-1">Качество контента</div>
                <div class="text-5xl font-black text-[#C8102E]">{{ report.text.score }}%</div>
              </div>

              <div class="grid grid-cols-2 gap-4">
                <div class="bg-[#F6F7F9] p-3 rounded-lg text-center">
                  <div class="text-[10px] text-gray-400 uppercase mb-1">Флеш</div>
                  <div class="font-bold">{{ report.text.flesch_index }}</div>
                </div>
                <div class="bg-[#F6F7F9] p-3 rounded-lg text-center">
                  <div class="text-[10px] text-gray-400 uppercase mb-1">Ганнинг</div>
                  <div class="font-bold">{{ report.text.gunning_index }}</div>
                </div>
                <div class="bg-[#F6F7F9] p-3 rounded-lg text-center">
                  <div class="text-[10px] text-gray-400 uppercase mb-1">Вода</div>
                  <div class="font-bold">{{ report.text.water_percentage }}%</div>
                </div>
                <div class="bg-[#F6F7F9] p-3 rounded-lg text-center">
                  <div class="text-[10px] text-gray-400 uppercase mb-1">Спам</div>
                  <div class="font-bold">{{ report.text.spam_percentage }}%</div>
                </div>
              </div>

              <div class="space-y-4">
                <div class="font-bold text-sm">АНАЛИЗ:</div>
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
  </div>
</template>
