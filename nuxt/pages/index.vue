<script setup lang="ts">
import { CATEGORIES } from '~/data/mockData'
</script>

<template>
  <div class="space-y-8">
    <div class="max-w-3xl">
      <h1 class="text-3xl font-bold text-gray-900 mb-2">Каталог строительных материалов</h1>
      <p class="text-lg text-gray-600">
        Демонстрационный стенд для измерения и улучшения видимости стройматериалов в ответах генеративного поиска.
      </p>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      <NuxtLink
        v-for="cat in CATEGORIES"
        :key="cat.key"
        :to="`/category/${cat.key}`"
        class="group bg-white p-6 rounded-xl border border-[#E5E7EB] hover:shadow-lg transition-all duration-300 flex flex-col h-full"
      >
        <h2 class="text-xl font-bold text-gray-900 mb-1 group-hover:text-[#C8102E] transition-colors">
          {{ cat.name }}
        </h2>
        <p class="text-sm font-medium text-[#0B6B3A] mb-4">
          марка «{{ cat.label }}»
        </p>
        <p class="text-sm text-[#6B7280] flex-grow line-clamp-3 leading-relaxed">
          {{ cat.blurb }}
        </p>
      </NuxtLink>
    </div>
  </div>
</template>
