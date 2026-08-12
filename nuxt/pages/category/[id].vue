<script setup lang="ts">
import { CATEGORIES, PRODUCTS } from '~/data/mockData'

const route = useRoute()
const categoryId = route.params.id as string

const category = CATEGORIES.find(c => c.key === categoryId)
const products = PRODUCTS.filter(p => p.category === categoryId)

if (!category) {
  throw createError({ statusCode: 404, statusMessage: 'Category not found' })
}
</script>

<template>
  <div class="space-y-8">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <h1 class="text-3xl font-bold text-gray-900">{{ category.name }}</h1>
      <button v-if="category.hasCalculator" class="inline-flex items-center px-4 py-2 bg-[#C8102E] text-white rounded-lg hover:bg-[#A60D26] transition-colors font-medium">
        → Калькулятор газоблока
      </button>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
      <NuxtLink
        v-for="prod in products"
        :key="prod.id"
        :to="`/product/${prod.id}`"
        class="group bg-white p-6 rounded-xl border border-[#E5E7EB] hover:shadow-lg transition-all duration-300"
      >
        <h3 class="font-bold text-gray-900 mb-2 group-hover:text-[#C8102E] transition-colors line-clamp-2">
          {{ prod.name }}
        </h3>
        <p class="text-sm text-[#6B7280] line-clamp-2">
          {{ prod.thin_description }}
        </p>
      </NuxtLink>
    </div>
  </div>
</template>
