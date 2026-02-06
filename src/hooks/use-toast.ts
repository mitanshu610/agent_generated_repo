import { toast } from 'sonner'

interface ToastOptions {
  title: string
  description?: string
  variant?: 'default' | 'destructive'
  duration?: number
}

export function useToast() {
  const showToast = ({ title, description, variant = 'default', duration = 5000 }: ToastOptions) => {
    if (variant === 'destructive') {
      toast.error(title, {
        description,
        duration,
      })
    } else {
      toast.success(title, {
        description,
        duration,
      })
    }
  }

  return {
    toast: showToast,
    dismiss: toast.dismiss,
  }
}
