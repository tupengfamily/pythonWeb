<!--
  TodosView — list + create/edit dialog for the personal todo list.

  Each todo has one of four body formats:
    - plain:    multi-line <textarea>
    - rich:     TipTap WYSIWYG (component: RichEditor)
    - markdown: <textarea> with `marked`-style preview toggle
    - code:     <textarea> with monospace + language hint
-->
<template>
  <div class="todos-view">
    <div class="header">
      <h2><el-icon><List /></el-icon> 待办</h2>
      <div class="header-actions">
        <el-input
          v-model="search"
          placeholder="搜索标题或内容"
          clearable
          size="default"
          style="width: 220px"
          @keyup.enter="reload"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-select v-model="statusFilter" placeholder="状态" clearable style="width: 110px" @change="reload">
          <el-option label="待办" value="pending" />
          <el-option label="已完成" value="done" />
        </el-select>
        <el-select v-model="categoryFilter" placeholder="分类" clearable style="width: 130px" @change="reload">
          <el-option v-for="c in knownCategories" :key="c" :label="c" :value="c" />
        </el-select>
        <el-button type="primary" :icon="Plus" @click="openCreate">新建</el-button>
      </div>
    </div>

    <div v-if="loading" class="loading"><el-skeleton :rows="6" animated /></div>
    <el-empty v-else-if="!items.length" description="还没有待办,点「新建」添加一个" />

    <ul v-else class="todo-list">
      <li
        v-for="t in items"
        :key="t.id"
        class="todo-item"
        :class="{ done: t.status === 'done', high: t.priority === 'high' }"
        @click="openEdit(t)"
      >
        <div class="head">
          <el-checkbox
            :model-value="t.status === 'done'"
            @click.stop
            @change="toggle(t)"
          />
          <span class="title">{{ t.title }}</span>
          <el-tag size="small" :type="badgeFor(t.content_type)">{{ typeLabel(t.content_type) }}</el-tag>
          <el-tag v-if="t.priority === 'high'" size="small" type="danger">高</el-tag>
          <el-tag v-else-if="t.priority === 'low'" size="small">低</el-tag>
          <el-tag v-if="t.category && t.category !== '默认'" size="small" effect="plain">{{ t.category }}</el-tag>
          <span class="spacer" />
          <el-button
            link
            :icon="Delete"
            @click.stop="confirmDelete(t)"
          />
        </div>
        <div v-if="t.body" class="body-preview" v-html="t.body_html || escape(t.body)" />
        <div class="meta">
          <span v-if="t.due_at" class="due">📅 {{ t.due_at }}</span>
          <span class="time">更新于 {{ shortTime(t.updated_at) }}</span>
          <span v-if="t.completed_at" class="time">完成于 {{ shortTime(t.completed_at) }}</span>
        </div>
      </li>
    </ul>

    <!-- Create / edit dialog -->
    <el-dialog
      v-model="dialogOpen"
      :title="editing ? '编辑待办' : '新建待办'"
      width="780px"
      destroy-on-close
      @close="resetDialog"
    >
      <el-form v-if="dialogOpen" :model="form" label-width="80px" size="default">
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="一句话说明这件事" />
        </el-form-item>
        <el-form-item label="内容类型">
          <el-radio-group v-model="form.content_type" @change="onTypeChange">
            <el-radio-button label="plain">纯文本</el-radio-button>
            <el-radio-button label="rich">富文本</el-radio-button>
            <el-radio-button label="markdown">Markdown</el-radio-button>
            <el-radio-button label="code">代码</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.content_type === 'code'" label="语言">
          <el-select v-model="form.code_language" placeholder="选语言" style="width: 160px" allow-create filterable>
            <el-option v-for="l in ['python','javascript','typescript','sql','bash','json','yaml','html','css','go','rust','java']" :key="l" :label="l" :value="l" />
          </el-select>
        </el-form-item>
        <el-form-item label="内容">
          <RichEditor
            v-if="form.content_type === 'rich'"
            v-model="form.body_json"
          />
          <el-input
            v-else
            v-model="form.body"
            type="textarea"
            :rows="form.content_type === 'code' ? 12 : 6"
            :placeholder="placeholderFor(form.content_type)"
            :class="form.content_type === 'code' ? 'code-textarea' : ''"
          />
        </el-form-item>
        <el-form-item label="分类">
          <el-input v-model="form.category" placeholder="默认" />
        </el-form-item>
        <el-form-item label="优先级">
          <el-radio-group v-model="form.priority">
            <el-radio-button label="low">低</el-radio-button>
            <el-radio-button label="normal">中</el-radio-button>
            <el-radio-button label="high">高</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="截止日期">
          <el-input v-model="form.due_at" placeholder="YYYY-MM-DD(可选)" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="tagsInput" placeholder="逗号分隔,如 紧急,后端,文档" @blur="syncTags" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogOpen = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, List, Plus, Search } from '@element-plus/icons-vue'
import { api } from '@/api'
import type { Todo, TodoContentType } from '@/api'
import RichEditor from '@/components/RichEditor.vue'

const items = ref<Todo[]>([])
const loading = ref(false)
const saving = ref(false)
const search = ref('')
const statusFilter = ref<string | undefined>()
const categoryFilter = ref<string | undefined>()
const knownCategories = ref<string[]>([])

const dialogOpen = ref(false)
const editing = ref<Todo | null>(null)
const form = reactive({
  title: '',
  content_type: 'plain' as TodoContentType,
  body: '',
  body_json: null as Record<string, any> | null,
  code_language: null as string | null,
  category: '默认',
  priority: 'normal' as 'low' | 'normal' | 'high',
  due_at: '',
  tags: [] as string[],
})
const tagsInput = ref('')

function resetDialog() {
  editing.value = null
  form.title = ''
  form.content_type = 'plain'
  form.body = ''
  form.body_json = null
  form.code_language = null
  form.category = '默认'
  form.priority = 'normal'
  form.due_at = ''
  form.tags = []
  tagsInput.value = ''
}

function openCreate() {
  resetDialog()
  dialogOpen.value = true
}

function openEdit(t: Todo) {
  editing.value = t
  form.title = t.title
  form.content_type = t.content_type
  form.body = t.body ?? ''
  form.body_json = t.body_json
  form.code_language = t.code_language
  form.category = t.category
  form.priority = t.priority
  form.due_at = t.due_at ?? ''
  form.tags = [...(t.tags || [])]
  tagsInput.value = form.tags.join(',')
  dialogOpen.value = true
}

function onTypeChange() {
  // Switching types invalidates the body — keep the user's plain text
  // for the moment so the dialog doesn't appear blank, but clear JSON
  // so a fresh rich-text session is created.
  if (form.content_type === 'rich') {
    form.body = ''
  } else {
    form.body_json = null
  }
}

function syncTags() {
  form.tags = tagsInput.value
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

async function reload() {
  loading.value = true
  try {
    const { data } = await api.listTodos({
      status: statusFilter.value as any,
      category: categoryFilter.value,
      search: search.value || undefined,
      page: 1,
      page_size: 100,
    })
    items.value = data.items
    knownCategories.value = Array.from(
      new Set(data.items.map((t) => t.category).filter(Boolean)),
    ).sort()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!form.title.trim()) {
    ElMessage.warning('请填写标题')
    return
  }
  syncTags()
  saving.value = true
  try {
    const payload: any = {
      title: form.title.trim(),
      content_type: form.content_type,
      category: form.category.trim() || '默认',
      priority: form.priority,
      tags: form.tags,
    }
    if (form.due_at.trim()) payload.due_at = form.due_at.trim()
    if (form.content_type === 'rich') {
      payload.body = JSON.stringify(form.body_json || {})
      payload.body_json = form.body_json
    } else {
      payload.body = form.body
    }
    if (form.content_type === 'code') payload.code_language = form.code_language

    if (editing.value) {
      await api.updateTodo(editing.value.id, payload)
      ElMessage.success('已保存')
    } else {
      await api.createTodo(payload)
      ElMessage.success('已创建')
    }
    dialogOpen.value = false
    await reload()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function toggle(t: Todo) {
  try {
    await api.toggleTodo(t.id)
    await reload()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function confirmDelete(t: Todo) {
  try {
    await ElMessageBox.confirm(`删除「${t.title}」?`, '确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.deleteTodo(t.id)
    ElMessage.success('已删除')
    await reload()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

function badgeFor(t: TodoContentType): 'primary' | 'success' | 'warning' | 'info' {
  switch (t) {
    case 'rich': return 'primary'
    case 'markdown': return 'success'
    case 'code': return 'warning'
    default: return 'info'
  }
}
function typeLabel(t: TodoContentType): string {
  return { plain: '文本', rich: '富文本', markdown: 'MD', code: '代码' }[t]
}
function placeholderFor(t: TodoContentType): string {
  return {
    plain: '简单记一些想法、备忘...',
    markdown: '# 标题\n\n写一些 **Markdown**...',
    code: '// 粘贴或写代码',
    rich: '',
  }[t]
}
function shortTime(s: string): string {
  return (s || '').replace('T', ' ').slice(0, 16)
}
function escape(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .slice(0, 200)
}

onMounted(reload)
</script>

<style scoped>
.todos-view { width: 100%; }
.header {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  margin-bottom: 16px;
}
.header h2 { margin: 0; font-size: 20px; display: flex; align-items: center; gap: 8px; }
.header-actions { display: flex; gap: 8px; align-items: center; margin-left: auto; }
.loading { padding: 20px 0; }
.todo-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; }
.todo-item {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
  padding: 12px 14px;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.1s;
}
.todo-item:hover { border-color: var(--primary-color); }
.todo-item.done { opacity: 0.6; }
.todo-item.done .title { text-decoration: line-through; }
.todo-item.high { border-left: 3px solid var(--el-color-danger); padding-left: 11px; }
.head { display: flex; align-items: center; gap: 8px; }
.title { font-size: 15px; font-weight: 500; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.spacer { flex: 1; }
.body-preview {
  margin-top: 8px; font-size: 13px; color: var(--text-secondary);
  line-height: 1.5;
  max-height: 60px; overflow: hidden; position: relative;
}
.body-preview :deep(*) { margin: 0; }
.meta { display: flex; gap: 12px; margin-top: 8px; font-size: 12px; color: var(--text-muted); }
.due { color: var(--el-color-warning); }
.code-textarea :deep(.el-textarea__inner) {
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 13px;
}
</style>
