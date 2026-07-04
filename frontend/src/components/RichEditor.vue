<!--
  RichEditor — TipTap-based WYSIWYG editor for the "rich" todo type.

  v-model is a TipTap JSON document (object), not a string. The parent
  component is expected to forward that JSON to the backend's
  body_json field; the backend re-renders body_html for read views.
-->
<template>
  <div class="rich-editor">
    <div v-if="editor" class="toolbar">
      <el-button-group size="small">
        <el-button :type="editor.isActive('bold') ? 'primary' : 'default'" @click="editor.chain().focus().toggleBold().run()">
          <strong>B</strong>
        </el-button>
        <el-button :type="editor.isActive('italic') ? 'primary' : 'default'" @click="editor.chain().focus().toggleItalic().run()">
          <em>I</em>
        </el-button>
        <el-button :type="editor.isActive('strike') ? 'primary' : 'default'" @click="editor.chain().focus().toggleStrike().run()">
          <s>S</s>
        </el-button>
        <el-button :type="editor.isActive('code') ? 'primary' : 'default'" @click="editor.chain().focus().toggleCode().run()">
          {'<>'}
        </el-button>
      </el-button-group>
      <el-button-group size="small" class="ml-8">
        <el-button :type="editor.isActive('heading', { level: 1 }) ? 'primary' : 'default'" @click="editor.chain().focus().toggleHeading({ level: 1 }).run()">H1</el-button>
        <el-button :type="editor.isActive('heading', { level: 2 }) ? 'primary' : 'default'" @click="editor.chain().focus().toggleHeading({ level: 2 }).run()">H2</el-button>
        <el-button :type="editor.isActive('heading', { level: 3 }) ? 'primary' : 'default'" @click="editor.chain().focus().toggleHeading({ level: 3 }).run()">H3</el-button>
      </el-button-group>
      <el-button-group size="small" class="ml-8">
        <el-button :type="editor.isActive('bulletList') ? 'primary' : 'default'" @click="editor.chain().focus().toggleBulletList().run()">• 列表</el-button>
        <el-button :type="editor.isActive('orderedList') ? 'primary' : 'default'" @click="editor.chain().focus().toggleOrderedList().run()">1. 列表</el-button>
        <el-button :type="editor.isActive('blockquote') ? 'primary' : 'default'" @click="editor.chain().focus().toggleBlockquote().run()">引用</el-button>
        <el-button :type="editor.isActive('codeBlock') ? 'primary' : 'default'" @click="editor.chain().focus().toggleCodeBlock().run()">代码块</el-button>
      </el-button-group>
      <el-button-group size="small" class="ml-8">
        <el-button @click="editor.chain().focus().setHorizontalRule().run()">— 分隔线</el-button>
        <el-button @click="editor.chain().focus().undo().run()">↶</el-button>
        <el-button @click="editor.chain().focus().redo().run()">↷</el-button>
      </el-button-group>
    </div>
    <EditorContent :editor="editor" class="editor-content" />
  </div>
</template>

<script setup lang="ts">
import { useEditor, EditorContent } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import { watch } from 'vue'

const props = defineProps<{
  modelValue: Record<string, any> | null
}>()
const emit = defineEmits<{
  'update:modelValue': [value: Record<string, any>]
}>()

const editor = useEditor({
  content: props.modelValue ?? { type: 'doc', content: [{ type: 'paragraph' }] },
  extensions: [StarterKit],
  onUpdate: ({ editor }) => {
    emit('update:modelValue', editor.getJSON())
  },
})

// Keep the editor in sync if the parent replaces modelValue (e.g. when
// a different todo is selected).
watch(
  () => props.modelValue,
  (val) => {
    if (!editor.value) return
    const current = editor.value.getJSON()
    if (JSON.stringify(current) === JSON.stringify(val)) return
    editor.value.commands.setContent(val ?? { type: 'doc', content: [{ type: 'paragraph' }] })
  },
)
</script>

<style scoped>
.rich-editor {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
  background: var(--bg-card);
  overflow: hidden;
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 6px 8px;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-secondary);
}
.toolbar :deep(.ml-8) { margin-left: 8px; }
.editor-content {
  min-height: 180px;
  max-height: 360px;
  overflow-y: auto;
  padding: 12px 14px;
  font-size: 14px;
  line-height: 1.6;
}
.editor-content :deep(.ProseMirror) {
  outline: none;
  min-height: 156px;
}
.editor-content :deep(h1) { font-size: 22px; font-weight: 600; margin: 8px 0; }
.editor-content :deep(h2) { font-size: 18px; font-weight: 600; margin: 8px 0; }
.editor-content :deep(h3) { font-size: 16px; font-weight: 600; margin: 8px 0; }
.editor-content :deep(p) { margin: 6px 0; }
.editor-content :deep(ul),
.editor-content :deep(ol) { padding-left: 22px; margin: 6px 0; }
.editor-content :deep(blockquote) {
  border-left: 3px solid var(--primary-color);
  padding-left: 10px;
  color: var(--text-secondary);
  margin: 6px 0;
}
.editor-content :deep(pre) {
  background: var(--bg-secondary);
  padding: 10px 12px;
  border-radius: var(--radius-sm, 4px);
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 13px;
  overflow-x: auto;
}
.editor-content :deep(code) {
  background: var(--bg-secondary);
  padding: 1px 4px;
  border-radius: 3px;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 13px;
}
.editor-content :deep(hr) { border: none; border-top: 1px solid var(--border-color); margin: 12px 0; }
</style>
