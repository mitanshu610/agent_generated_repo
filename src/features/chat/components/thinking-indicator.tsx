import { memo, useState } from 'react'
import { cn } from '@/lib/utils'
import { ChevronDown, ChevronRight, Brain } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '@/components/ui/collapsible'

interface ThinkingIndicatorProps {
  content: string
  className?: string
}

export const ThinkingIndicator = memo(function ThinkingIndicator({
  content,
  className,
}: ThinkingIndicatorProps) {
  const [isOpen, setIsOpen] = useState(false)

  if (!content) return null

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen} className={cn('my-2', className)}>
      <CollapsibleTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-2 px-2 text-muted-foreground hover:text-foreground"
        >
          <Brain className="h-4 w-4" />
          <span className="text-sm">Thinking...</span>
          {isOpen ? (
            <ChevronDown className="h-4 w-4" />
          ) : (
            <ChevronRight className="h-4 w-4" />
          )}
        </Button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="mt-2 rounded-lg border border-border bg-muted/50 p-3">
          <p className="whitespace-pre-wrap text-sm text-muted-foreground">
            {content}
          </p>
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
})
