<template>
  <div class="password-input">
    <input
      :type="visible ? 'text' : 'password'"
      :value="modelValue"
      :placeholder="placeholder"
      :required="required"
      :minlength="minlength || undefined"
      :autocomplete="autocomplete"
      @input="$emit('update:modelValue', $event.target.value)"
    />
    <button
      v-if="modelValue"
      type="button"
      class="password-toggle"
      :aria-label="visible ? '隐藏密码' : '显示密码'"
      :aria-pressed="visible"
      :title="visible ? '隐藏密码' : '显示密码'"
      @click="visible = !visible"
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12Z" />
        <circle cx="12" cy="12" r="3" />
        <path v-if="!visible" d="M3 3 21 21" />
      </svg>
    </button>
  </div>
</template>

<script>
export default {
  name: 'PasswordInput',
  props: {
    modelValue: { type: String, default: '' },
    placeholder: { type: String, default: '' },
    required: { type: Boolean, default: false },
    minlength: { type: Number, default: 0 },
    autocomplete: { type: String, default: 'current-password' }
  },
  emits: ['update:modelValue'],
  data() {
    return { visible: false }
  },
  watch: {
    modelValue(value) {
      if (!value) this.visible = false
    }
  }
}
</script>

<style scoped>
.password-input {
  position: relative;
  width: 100%;
}

.password-toggle {
  position: absolute;
  top: 50%;
  right: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--askora-accent);
  cursor: pointer;
  transform: translateY(-50%);
}

.password-toggle:hover {
  background: #f1ecff;
}

.password-toggle:focus-visible {
  outline: 2px solid var(--askora-accent-focus);
  outline-offset: 1px;
}

.password-toggle svg {
  width: 20px;
  height: 20px;
}
</style>
