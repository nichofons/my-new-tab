<script lang="ts">
  // Anki: cards due today, in Anki's colors, and a review right here. Reviewing drives Anki desktop's own reviewer
  // through AnkiConnect, so Anki picks the cards and records the answers. Space shows the answer, 1–4 answer
  // (while the card has focus: elsewhere 1–9 open bookmarks). Hidden while privacy mode is on.
  import AnkiCardView from '../components/AnkiCardView.svelte';
  import Card from '../components/Card.svelte';
  import { ankiApi, HttpError, type ReviewCard, type Widgets } from '../lib/api';

  let { entry, privacy = false }: { entry: Widgets['anki'] | undefined; privacy?: boolean } = $props();

  const data = $derived(entry?.data);
  const ANKIWEB = 'https://ankiweb.net/decks';

  let card = $state<ReviewCard | null>(null);
  let shown = $state(false); // the answer side is showing
  let busy = $state(false);
  let problem = $state('');
  let finished = $state(''); // the deck just finished
  let box = $state<HTMLElement>();

  // Decks are reviewed in a set order (config.json → anki.reviewOrder, else the card's order): each one until it's
  // done, then the next. `done` remembers decks finished here, since the counts catch up a moment later.
  let done = $state<string[]>([]);
  const order = $derived(data?.reviewOrder.length ? data.reviewOrder : (data?.decks ?? []).map((d) => d.name));
  const dueOf = (name: string) => data?.decks.find((d) => d.name === name)?.due ?? 0;
  const queue = $derived(order.filter((name) => dueOf(name) > 0 && !done.includes(name)));

  // Pick up a review already open in Anki (say, after a reload).
  $effect(() => {
    if (privacy) {
      card = null;
      return;
    }
    ankiApi.review().then((s) => setCard(s.card ?? null), () => {});
  });

  function setCard(next: ReviewCard | null, done = ''): void {
    card = next;
    shown = false;
    finished = next ? '' : done;
  }

  async function run(fn: () => Promise<{ card?: ReviewCard | null }>, done = ''): Promise<void> {
    busy = true;
    problem = '';
    try {
      setCard((await fn()).card ?? null, done);
      box?.focus();
    } catch (e) {
      problem = e instanceof HttpError ? e.message : "Couldn't reach Anki";
      if (e instanceof HttpError && e.status === 409) ankiApi.review().then((s) => setCard(s.card ?? null), () => {});
    } finally {
      busy = false;
    }
  }

  // The next deck in the order with cards left (a deck Anki says is empty counts as done).
  async function nextDeck(): Promise<{ card: ReviewCard | null }> {
    for (const name of queue) {
      const s = await ankiApi.startReview(name);
      if (s.card) return { card: s.card };
      done = [...done, name];
    }
    return { card: null };
  }

  const start = () => run(nextDeck, finished);

  async function answer(ease: number): Promise<void> {
    if (!card) return;
    const deck = card.deck;
    await run(async () => {
      const s = await ankiApi.answer(card!.cardId, ease);
      if (s.card) return s;
      done = [...done, deck]; // this deck is finished: on to the next one
      finished = deck;
      return nextDeck();
    }, deck);
  }

  async function stop(): Promise<void> {
    setCard(null);
    await ankiApi.stopReview().catch(() => {});
  }

  const LABELS: Record<number, string> = { 1: 'Again', 2: 'Hard', 3: 'Good', 4: 'Easy' };

  // Showing the answer here shows it in Anki too, so Anki plays the readings as in a normal review.
  function reveal(): void {
    if (!card || shown) return;
    shown = true;
    ankiApi.showAnswer(card.cardId).catch((e) => (problem = e instanceof HttpError ? e.message : "Couldn't reach Anki"));
  }

  const hasAudio = $derived(!!card && (shown ? card.answerAudio : card.questionAudio));

  function onkey(e: KeyboardEvent): void {
    if (!card || busy || e.ctrlKey || e.metaKey || e.altKey) return;
    if (!shown && (e.key === ' ' || e.key === 'Enter')) {
      reveal();
    } else if (e.key.toLowerCase() === 'r' && hasAudio) {
      ankiApi.replay().catch(() => {});
    } else if (shown && card.buttons.includes(Number(e.key))) {
      answer(Number(e.key));
    } else if (shown && (e.key === ' ' || e.key === 'Enter')) {
      answer(3); // like Anki: space on the answer side means Good
    } else {
      return;
    }
    e.preventDefault();
    e.stopPropagation();
  }
</script>

<!-- Before the first good read there's nothing to be stale, so the error is explained in the body instead. -->
<Card title="Anki" updatedAt={entry?.updatedAt} error={data ? entry?.error : null}>
  {#if !data}
    {#if entry?.error}
      <p class="empty">
        {entry.error}. Open Anki desktop; if it's already open, install the
        <a class="inline" href="https://ankiweb.net/shared/info/2055492159">AnkiConnect</a> add-on.
      </p>
    {:else}
      <p class="empty">Loading…</p>
    {/if}
  {:else}
    <a class="summary" href={ANKIWEB} title="Open AnkiWeb">
      <span class="total">
        {#if data.due}
          <span class="big">{data.due}</span>
          <span class="label">due</span>
          <span class="split">
            <span class="n">{data.new} new</span>
            <span class="l">{data.learn} learning</span>
            <span class="r">{data.review} review</span>
          </span>
        {:else}
          <span class="done">All caught up</span>
        {/if}
      </span>
    </a>
    <div class="below">
      {#if data.reviewedToday != null}<span class="today">{data.reviewedToday} reviewed today</span>{/if}
    </div>

    {#if !privacy}
      {#if card}
        <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
        <div class="review-box" role="group" tabindex="0" bind:this={box} onkeydown={onkey} aria-label="Anki card from {card.deck}">
          <div class="deckline">
            <span>{card.deck}</span>
            {#if hasAudio}
              <button type="button" class="replay" title="Play the audio again (R)" aria-label="Play the audio again" onclick={() => ankiApi.replay().catch(() => {})}>▶</button>
            {/if}
            <button type="button" class="stop" title="Stop reviewing" onclick={stop}>×</button>
          </div>
          <div class="face">
            <AnkiCardView html={shown ? card.answer : card.question} css={card.css} />
          </div>
          {#if shown}
            <div class="answers">
              {#each card.buttons as ease (ease)}
                <button type="button" class="ease e{ease}" disabled={busy} onclick={() => answer(ease)}>
                  <span class="iv">{card.nextReviews[ease - 1] ?? ''}</span>
                  {LABELS[ease] ?? ease}
                </button>
              {/each}
            </div>
          {:else}
            <button type="button" class="show" disabled={busy} onclick={reveal}>Show answer</button>
          {/if}
        </div>
      {:else if queue.length}
        <button type="button" class="show start" disabled={busy} onclick={start}>
          Review <span class="next">{queue[0]} · {dueOf(queue[0])}{queue.length > 1 ? `, then ${queue.length - 1} more` : ''}</span>
        </button>
      {:else if finished}
        <p class="finished">Complete</p>
      {/if}
      {#if problem}<p class="warn">{problem}</p>{/if}
    {/if}
    {#if data.syncError}<p class="warn">Sync failed: {data.syncError}</p>{/if}
    {#if data.unknown.length}<p class="warn">No such deck in Anki: {data.unknown.join(', ')}</p>{/if}
  {/if}
</Card>

<style>
  .n {
    color: var(--anki-new);
  }

  .l {
    color: var(--anki-learn);
  }

  .r {
    color: var(--anki-review);
  }

  .summary {
    display: block;
    margin: -6px;
    padding: 6px;
    border-radius: 10px;
    color: inherit;
    transition: background 0.12s;
  }

  .summary:hover {
    background: var(--surface-hover);
  }

  .total {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 4px 8px;
  }

  .big {
    font-size: 2.2rem;
    font-weight: 600;
    line-height: 1.1;
  }

  .label {
    color: var(--text-muted);
  }

  .split {
    display: flex;
    gap: 10px;
    margin-left: auto;
    font-size: 0.8rem;
  }

  .done {
    font-size: 1.1rem;
    color: var(--ok);
  }

  .below {
    display: flex;
    align-items: baseline;
    margin-top: 2px;
  }

  .review-box {
    display: flex;
    flex-direction: column;
    margin-top: 10px;
    border-top: 1px solid var(--border);
    padding-top: 8px;
    outline: none;
  }

  .deckline {
    display: flex;
    align-items: center;
    font-size: 0.72rem;
    color: var(--text-muted);
  }

  .replay {
    margin-left: auto;
    border: none;
    background: none;
    color: var(--text-muted);
    font-size: 0.75rem;
    cursor: pointer;
  }

  .replay:hover {
    color: var(--text);
  }

  .replay + .stop {
    margin-left: 4px;
  }

  .stop {
    margin-left: auto;
    border: none;
    background: none;
    color: var(--text-muted);
    font-size: 1rem;
    line-height: 1;
    cursor: pointer;
  }

  .stop:hover {
    color: var(--text);
  }

  .face {
    height: 200px;
    overflow-y: auto;
    scrollbar-width: thin;
    margin: 4px 0 8px;
  }

  .show,
  .ease {
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--surface-hover);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
    cursor: pointer;
  }

  .show {
    padding: 8px;
  }

  .start {
    margin-top: 10px;
    width: 100%;
  }

  .next {
    color: var(--text-muted);
    font-size: 0.75rem;
  }

  .answers {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
    gap: 6px;
  }

  .ease {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 4px 0 6px;
  }

  .iv {
    font-size: 0.68rem;
    color: var(--text-muted);
  }

  .e1 { color: #ff6b6b; }
  .e2 { color: var(--text-muted); }
  .e3 { color: #69db7c; }
  .e4 { color: #74c0fc; }

  .show:hover:not(:disabled),
  .ease:hover:not(:disabled) {
    border-color: var(--text-muted);
  }

  .finished {
    margin: 8px 0 0;
    font-size: 0.8rem;
    color: var(--ok);
  }

  .today {
    font-size: 0.78rem;
    color: var(--text-muted);
  }

  .empty {
    margin: 6px 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .inline {
    color: var(--accent);
  }

  .warn {
    margin: 8px 0 0;
    font-size: 0.75rem;
    color: var(--warn);
  }
</style>
