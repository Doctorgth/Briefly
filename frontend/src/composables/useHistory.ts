import { ref } from 'vue'
import { clearAllHistory, deleteHistoryItem, fetchHistory } from '@/api/meetingApi'
import type { HistoryItem } from '@/types/meeting'

export function useHistory() {
  const items = ref<HistoryItem[]>([])
  const isLoading = ref(false)
  const isOpen = ref(false)
  const error = ref<string | null>(null)

  async function refreshHistory() {
    isLoading.value = true
    error.value = null
    try {
      const response = await fetchHistory()
      items.value = response.items
    } catch {
      error.value = 'Не удалось загрузить историю.'
    } finally {
      isLoading.value = false
    }
  }

  async function removeItem(itemId: string): Promise<boolean> {
    error.value = null
    try {
      await deleteHistoryItem(itemId)
      items.value = items.value.filter((entry) => entry.id !== itemId)
      return true
    } catch {
      error.value = 'Не удалось удалить запись.'
      return false
    }
  }

  async function clearAll(): Promise<boolean> {
    error.value = null
    try {
      await clearAllHistory()
      items.value = []
      return true
    } catch {
      error.value = 'Не удалось очистить историю.'
      return false
    }
  }

  function open() {
    isOpen.value = true
    refreshHistory()
  }

  function close() {
    isOpen.value = false
  }

  function toggle() {
    if (isOpen.value) {
      close()
    } else {
      open()
    }
  }

  return {
    items,
    isLoading,
    isOpen,
    error,
    refreshHistory,
    removeItem,
    clearAll,
    open,
    close,
    toggle,
  }
}
