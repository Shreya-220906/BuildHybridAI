import { useMutation, useQueryClient } from '@tanstack/react-query';
import { INVALIDATE } from '../queryKeys';
import { useUiStore } from '../../store/uiStore';
import { ApiError } from '../client';

/** Mutation wrapper: invalidates case/list/alert caches and toasts API errors. */
export function useAct<V, R = any>(fn: (v: V) => Promise<R>, opts: { silent?: boolean; invalidate?: string[] } = {}) {
  const qc = useQueryClient(); const toast = useUiStore((s) => s.toast);
  return useMutation<R, ApiError, V>({
    mutationFn: fn,
    onSuccess: () => (opts.invalidate ?? INVALIDATE).forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
    onError: (e) => { if (!opts.silent) toast(e.message || 'Something went wrong', 'error'); },
  });
}
