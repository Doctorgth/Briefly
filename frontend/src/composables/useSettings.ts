import { ref } from 'vue'
import { ApiRequestError } from '@/api/httpClient'
import {
  fetchUserSettings,
  resetUserSettings,
  saveUserSettings,
} from '@/api/meetingApi'
import type {
  UserSettingsResponse,
  UserSettingsUpdatePayload,
} from '@/types/meeting'

export function useSettings(onChanged?: () => void) {
  const settings = ref<UserSettingsResponse | null>(null)
  const isOpen = ref(false)
  const isLoading = ref(false)
  const isSaving = ref(false)
  const error = ref<string | null>(null)

  async function refreshSettings() {
    isLoading.value = true
    error.value = null
    try {
      settings.value = await fetchUserSettings()
    } catch {
      error.value = 'Не удалось загрузить настройки.'
    } finally {
      isLoading.value = false
    }
  }

  async function save(payload: UserSettingsUpdatePayload): Promise<boolean> {
    isSaving.value = true
    error.value = null
    try {
      settings.value = await saveUserSettings(payload)
      onChanged?.()
      return true
    } catch (err) {
      if (err instanceof ApiRequestError) {
        error.value = err.message
      } else {
        error.value = 'Не удалось сохранить настройки.'
      }
      return false
    } finally {
      isSaving.value = false
    }
  }

  async function resetToDemo(): Promise<boolean> {
    isSaving.value = true
    error.value = null
    try {
      settings.value = await resetUserSettings()
      onChanged?.()
      return true
    } catch {
      error.value = 'Не удалось сбросить настройки.'
      return false
    } finally {
      isSaving.value = false
    }
  }

  function open() {
    isOpen.value = true
    error.value = null
    refreshSettings()
  }

  function close() {
    isOpen.value = false
    error.value = null
  }

  return {
    settings,
    isOpen,
    isLoading,
    isSaving,
    error,
    refreshSettings,
    save,
    resetToDemo,
    open,
    close,
  }
}
