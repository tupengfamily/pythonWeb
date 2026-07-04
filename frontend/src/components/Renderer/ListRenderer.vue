<template>
  <el-table :data="data" stripe class="list-table" @row-click="onRowClick">
    <el-table-column
      v-for="col in visibleColumns"
      :key="col.key"
      :prop="col.key"
      :label="col.label || col.key"
      :width="col.width"
      :formatter="(row: any) => formatValue(row[col.key], col.formatter)"
      :show-overflow-tooltip="true"
    />
  </el-table>
  <el-empty v-if="data.length === 0" description="暂无数据" />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { formatValue } from '@/utils/format'
import type { Article } from '@/api'

const props = defineProps<{ data: Article[]; plugin: any }>()

const visibleColumns = computed(() => {
  return (props.plugin?.columns || []).filter((c: any) => c.key !== 'cover')
})

function onRowClick(row: Article) {
  window.open(row.url, '_blank', 'noopener')
}
</script>

<style scoped>
.list-table {
  border-radius: var(--radius-md);
  overflow: hidden;
}
</style>