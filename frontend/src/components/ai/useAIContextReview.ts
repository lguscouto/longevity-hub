import { useCallback, useEffect, useRef, useState } from 'react';
import { requestJson } from '../../lib/api';
import type { ReviewedContext, TimeWindow } from './types';

type PreviewInput =
  | { action: 'chat'; prompt: string }
  | { action: 'analysis'; time_window: TimeWindow }
  | { action: 'supplements'; date_ref: string }
  | { action: 'synthesis'; metric: string; date_ref: string };

type ReviewPreview = {
  time_window?: TimeWindow;
  provider: string;
  model: string;
  privacy_mode: string;
  user_prompt: string;
  system_prompt: string;
  review_hash: string;
};

type LocalPreview = { local_result: { text: string; note?: string } };
type ReviewOutcome = { reviewHash: string; reviewed: ReviewedContext } | LocalPreview;

export type PendingAIReview = {
  actionLabel: string;
  preview: ReviewPreview;
};

export function useAIContextReview() {
  const [pending, setPending] = useState<PendingAIReview | null>(null);
  const request = useRef<AbortController | null>(null);
  const answer = useRef<((confirmed: boolean) => void) | null>(null);

  const stopReview = useCallback(() => {
    request.current?.abort();
    request.current = null;
    const resolve = answer.current;
    answer.current = null;
    resolve?.(false);
  }, []);

  useEffect(() => stopReview, [stopReview]);

  const finishReview = useCallback((confirmed: boolean) => {
    setPending(null);
    if (!confirmed) {
      stopReview();
      return;
    }
    const resolve = answer.current;
    answer.current = null;
    resolve?.(true);
  }, [stopReview]);

  const cancelReview = useCallback(() => {
    stopReview();
    setPending(null);
  }, [stopReview]);

  async function requestReview(actionLabel: string, input: PreviewInput): Promise<ReviewOutcome | null> {
    if (request.current) return null;
    const controller = new AbortController();
    request.current = controller;
    try {
      const preview = await requestJson<ReviewPreview | LocalPreview>('/api/ai/context-preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(input),
        signal: controller.signal,
      });
      if (controller.signal.aborted) return null;
      if (preview && 'local_result' in preview) {
        if (input.action === 'synthesis' && typeof preview.local_result?.text === 'string') return preview;
        throw new Error('Não foi possível preparar a prévia dos dados para envio.');
      }
      if (!preview?.review_hash || !preview.provider || !preview.model
        || typeof preview.user_prompt !== 'string' || typeof preview.system_prompt !== 'string') {
        throw new Error('Não foi possível preparar a prévia dos dados para envio.');
      }
      const confirmed = await new Promise<boolean>((resolve) => {
        answer.current = resolve;
        setPending({ actionLabel, preview });
      });
      return confirmed && !controller.signal.aborted ? {
        reviewHash: preview.review_hash,
        reviewed: {
          provider: preview.provider,
          model: preview.model,
          privacy: preview.privacy_mode,
          window: preview.time_window,
        },
      } : null;
    } catch (error) {
      if (controller.signal.aborted) return null;
      throw error;
    } finally {
      if (request.current === controller) request.current = null;
    }
  }

  return { pending, requestReview, finishReview, cancelReview };
}
