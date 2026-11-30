/**
 * The public portfolio's content and channel model.
 *
 * Every project in the catalog is a channel. A channel's kind (trailer,
 * commercial or idea) comes from the project's `format` field on the server.
 * Projects whose format is still empty fall back to KIND_OVERRIDES below.
 *
 * Assumptions to replace (also listed in DESIGN.md):
 * - Cold Chain and Feeling This Way have no brief or prompt on record, so they
 *   are filed as ideas. Set their format on the server or edit the map.
 * - No project is a commercial yet. Commercials appear in the guide as soon as
 *   one project has the format "commercial".
 * - There is no public contact address yet, so the footer has none.
 */
import { featuredTake, type Project, type Take } from '$lib/ui/studio.svelte';

export type Kind = 'trailer' | 'commercial' | 'music' | 'idea';

export const KINDS: { kind: Kind; label: string; plural: string }[] = [
  { kind: 'trailer', label: 'Trailer', plural: 'Trailers' },
  { kind: 'commercial', label: 'Commercial', plural: 'Commercials' },
  { kind: 'music', label: 'Music video', plural: 'Music videos' },
  { kind: 'idea', label: 'Idea', plural: 'Ideas' },
];

/** Used only while a project's server `format` is empty. Keyed by run id. */
const KIND_OVERRIDES: Record<string, Kind> = {
  'review-a8b0c8d0d881ae4796432882b93a1d8d': 'idea', // Cold Chain (assumed)
  'review-9fc314a1a609125727986184d32ade41': 'music', // Feeling This Way (assumed from the title)
};

/**
 * Drafted from each project's own take prompt while its server logline is
 * empty. Replace by setting the logline in the studio (Projects page).
 */
const LOGLINE_DRAFTS: Record<string, string> = {
  'review-ed6cb220a79a93dce07f215a6a9229b6':
    'An eighteen-year-old on a nursing-home delivery route finds an unlikely friend in one of his patients, until the friend dies and the route starts to feel wrong.',
  'review-c70b4c3ea223a3c6aa9d1cede8c3d0dd':
    'In a future Ibiza, an amnesiac student is mistaken for his missing twin, a famous DJ, and has until sunrise to learn who is turning the crowd violent.',
};

/** The public logline: the server's, a drafted one, or nothing. Never a placeholder sentence. */
export function loglineOf(project: Project) {
  const text = (project.detail.logline || project.summary.logline || '').trim();
  return text || LOGLINE_DRAFTS[project.runId] || '';
}

export const site = {
  name: 'Trailer Feed',
  url: 'https://www.trailerfeed.video',
  statement: 'Trailers, commercials and ideas, directed with AI video models.',
  description:
    'Trailer Feed is a screening channel of AI-directed trailers, commercials and story ideas, each shown with every take it went through.',
  about:
    'Each channel is one project. Its takes stay on record from the first render to the cut on air, so you can watch an idea get sharper.',
};

export function kindOf(project: Project): Kind {
  const format = (project.detail.format || project.summary.format || '').toLowerCase().trim();
  if (format === 'trailer') return 'trailer';
  if (format === 'commercial') return 'commercial';
  if (format === 'music video') return 'music';
  if (format) return 'idea';
  return KIND_OVERRIDES[project.runId] ?? 'trailer';
}

export function kindLabel(kind: Kind) {
  return KINDS.find((k) => k.kind === kind)?.label ?? 'Trailer';
}

export interface Channel {
  number: number;
  /** "03" */
  code: string;
  kind: Kind;
  project: Project;
  take: Take | undefined;
  poster: string | undefined;
  /** True when the project has its own title-card image; the wall then shows no text title. */
  titleCard?: boolean;
  logline: string;
}

/** Oldest project is channel 01, so numbers stay put as new work arrives. */
export function channelsOf(projects: Project[]): Channel[] {
  return [...projects]
    .filter((project) => project.takes.length > 0)
    .sort((a, b) => a.created.localeCompare(b.created) || a.runId.localeCompare(b.runId))
    .map((project, index) => {
      const take = featuredTake(project);
      return {
        number: index + 1,
        code: String(index + 1).padStart(2, '0'),
        kind: kindOf(project),
        project,
        take,
        poster: project.projectThumbnailUrl || take?.artifact.thumbnail_url,
        titleCard: !!project.projectThumbnailUrl,
        logline: loglineOf(project),
      };
    });
}

export function monthYear(iso: string | undefined) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat('en', { month: 'short', year: 'numeric' }).format(date);
}

/** The model that rendered the on-air take, or the most used one across takes. */
export function modelOf(channel: Channel) {
  if (channel.take?.model) return channel.take.model;
  const counts = new Map<string, number>();
  for (const take of channel.project.takes) if (take.model) counts.set(take.model, (counts.get(take.model) ?? 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? '';
}

export function timecode(seconds: number) {
  if (!Number.isFinite(seconds) || seconds < 0) return '00:00';
  const whole = Math.floor(seconds);
  return `${String(Math.floor(whole / 60)).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`;
}
