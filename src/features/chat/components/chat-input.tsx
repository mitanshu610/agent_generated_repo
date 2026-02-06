import { useState, useCallback, useRef, type KeyboardEvent } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Send, Square, Paperclip, Mic } from 'lucide-react'

interface ChatInputProps {
  onSend: (message: string) => void
  onStop?: () => void
  isStreaming?: boolean
  disabled?: boolean
  placeholder?: string
  maxLength?: number
  className?: string
}

export function ChatInput({
  onSend,
  onStop,
  isStreaming = false,
  disabled = false,
  placeholder = 'Type a message...',
  maxLength = 10000,
  className,
}: ChatInputProps) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const handleSend = useCallback(() => {
    if (value.trim() && !disabled && !isStreaming) {
      onSend(value.trim())
      setValue('')
      // Reset textarea height
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto'
      }
    }
  }, [value, disabled, isStreaming, onSend])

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

  const characterCount = value.length
  const isNearLimit = characterCount > maxLength * 0.9

  return (
    <div className={cn('border-t bg-background p-4', className)}>
      <div className="mx-auto max-w-3xl">
        <div className="relative flex items-end gap-2">
          {/* Attachment button */}
          <Button
            variant="ghost"
            size="icon"
            className="shrink-0"
            disabled={disabled || isStreaming}
            aria-label="Attach file"
          >
            <Paperclip className="h-5 w-5" />
          </Button>

          {/* Text input */}
          <div className="relative flex-1">
            <Textarea
              ref={textareaRef}
              value={value}
              onChange={handleChange}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              disabled={disabled || isStreaming}
              className="min-h-[44px] max-h-[200px] resize-none pr-12"
              rows={1}
              aria-label="Message input"
            />

            {/* Character count */}
            {isNearLimit && (
              <span
                className={cn(
                  'absolute bottom-2 right-2 text-xs',
                  characterCount >= maxLength
                    ? 'text-destructive'
                    : 'text-muted-foreground'
                )}
              >
                {characterCount}/{maxLength}
              </span>
            )}
          </div>

          {/* Voice input button */}
          <Button
            variant="ghost"
            size="icon"
            className="shrink-0"
            disabled={disabled || isStreaming}
            aria-label="Voice input"
          >
            <Mic className="h-5 w-5" />
          </Button>

          {/* Send/Stop button */}
          {isStreaming ? (
            <Button
              variant="destructive"
              size="icon"
              onClick={onStop}
              aria-label="Stop generating"
            >
              <Square className="h-5 w-5" />
            </Button>
          ) : (
            <Button
              variant="default"
              size="icon"
              onClick={handleSend}
              disabled={!value.trim() || disabled}
              aria-label="Send message"
            >
              <Send className="h-5 w-5" />
            </Button>
          )}
        </div>

        {/* Helper text */}
        <p className="mt-2 text-center text-xs text-muted-foreground">
          Press Enter to send, Shift + Enter for new line
        </p>
      </div>
    </div>
  )
}
