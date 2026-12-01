export function validateAuthForm(form) {
  form.querySelectorAll('[aria-invalid="true"]').forEach((input) => {
    input.removeAttribute('aria-invalid')
  })

  for (const input of form.querySelectorAll('input[required]')) {
    const label = input.closest('.form-group')?.querySelector('label')?.textContent.trim() || '此项'
    const value = input.value.trim()
    let message = ''

    if (!value) {
      message = `请输入${label}`
    } else if (input.validity.typeMismatch) {
      message = `请输入有效的${label}`
    } else if (input.minLength > 0 && input.value.length < input.minLength) {
      message = `${label}至少需要 ${input.minLength} 个字符`
    }

    if (message) {
      input.setAttribute('aria-invalid', 'true')
      input.focus()
      return message
    }
  }

  return ''
}
