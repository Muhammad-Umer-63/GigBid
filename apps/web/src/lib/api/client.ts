import createClient from 'openapi-fetch'
import type { components, paths } from './schema'

const client = createClient<paths>()

export type Job = components['schemas']['Job']
export type Run = components['schemas']['RunView']
export type Kind = Run['kind']
export type ReviewInput = components['schemas']['ReviewInput']
export type RagReport = components['schemas']['RagReport']
export type Checkpoint = components['schemas']['CheckpointStep']

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

function read<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.response.ok && result.data !== undefined) return result.data
  const error = result.error
  const detail = error && typeof error === 'object' && 'detail' in error ? error.detail : undefined
  const fallback = result.response.status >= 500
    ? 'The API is unavailable. Check the FastAPI server and local services.'
    : 'The request could not be completed.'
  throw new ApiError(result.response.status, typeof detail === 'string' ? detail : fallback)
}

export const api = {
  async jobs() {
    return read(await client.GET('/api/jobs')).jobs
  },
  async job(jobId: string) {
    return read(await client.GET('/api/jobs/{job_id}', { params: { path: { job_id: jobId } } })).job
  },
  async bid(jobId: string, thread: string) {
    return read(await client.POST('/api/jobs/{job_id}/bids', {
      params: { path: { job_id: jobId } }, body: { thread_id: thread, freelancer_id: 'sample-ai-engineer' },
    }))
  },
  async conversation(jobId: string, thread: string, message: string, day?: string) {
    return read(await client.POST('/api/jobs/{job_id}/conversations', {
      params: { path: { job_id: jobId } }, body: { thread_id: thread, message, day },
    }))
  },
  async run(kind: Kind, thread: string) {
    return read(await client.GET('/api/runs/{kind}/{thread_id}', {
      params: { path: { kind, thread_id: thread } },
    }))
  },
  async history(kind: Kind, thread: string) {
    return read(await client.GET('/api/runs/{kind}/{thread_id}/history', {
      params: { path: { kind, thread_id: thread } },
    }))
  },
  async review(kind: Kind, thread: string, body: ReviewInput) {
    return read(await client.POST('/api/runs/{kind}/{thread_id}/approval', {
      params: { path: { kind, thread_id: thread } }, body,
    }))
  },
  async rag() {
    return read(await client.GET('/api/evaluations/rag'))
  },
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Could not reach the API. Check the local server.'
}
