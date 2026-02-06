import { useState, useCallback, useRef, type KeyboardEvent } from 'react'

interface UseChatInputOptions {
  maxLength?: number
  onSend: (message: string) => void
  isDisabled?: boolean
}

export function useChatInput(options: UseChatInputOptions) {
  const { maxLength = 10000, onSend, isDisabled = false } = options
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const handleSend = useCallback(() => {
    if (value.trim() && !isDisabled) {
      onSend(value.trim())
      setValue('')
      // Reset textarea height
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto'
      }
    }
  }, [value, isDisabled, onSend])

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        handleSend()
      }
    },
    [handleSend]
  )

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      const newValue = e.target.value
      if (newValue.length <= maxLength) {
        setValue(newValue)
        // Auto-resize textarea
        e.target.style.height = 'auto'
        e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`
      }
    },
    [maxLength]
  )

  const clear = useCallback(() => {
    setValue('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }, [])

  return {
    value,
    setValue,
    textareaRef,
    handleSend,
    handleKeyDown,
    handleChange,
    clear,
    characterCount: value.length,
    isNearLimit: value.length > maxLength * 0.9,
    isAtLimit: value.length >= maxLength,
    canSend: value.trim().length > 0 && !isDisabled,
  }
}
