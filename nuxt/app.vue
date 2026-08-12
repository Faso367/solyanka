<template>
  <div class="min-h-screen bg-[#F6F7F9]">
    <nav class="bg-white border-b border-[#E5E7EB] sticky top-0 z-50">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between h-16 items-center">
          <div class="flex items-center space-x-8">
            <NuxtLink to="/" class="text-2xl font-extrabold text-[#C8102E]">
              Строевик
            </NuxtLink>
            <div class="hidden sm:flex space-x-6">
              <NuxtLink to="/" class="text-gray-900 hover:text-[#C8102E] px-3 py-2 text-sm font-medium transition-colors">
                Каталог
              </NuxtLink>
              <NuxtLink to="/audit" class="text-gray-900 hover:text-[#C8102E] px-3 py-2 text-sm font-medium transition-colors">
                URL Audit
              </NuxtLink>
            </div>
          </div>
        </div>
      </div>
    </nav>

    <main class="max-w-7xl mx-auto py-6 px-4 sm:px-6 lg:px-8">
      <NuxtPage />
    </main>
  </div>
</template>

<style>
body {
  font-family: 'Inter', sans-serif;
}
</style>
