export const PhotoTile = {
    rotateMs: 50000,
    FADE_MS: 550,
    MIN_ROTATE_MS: 5000,
    RETRY_MS: 5000,
    // Fill the tile when photo and tile aspect ratios are within this factor; otherwise show it whole
    COVER_MAX_RATIO: 1.3,

    active: false,
    failures: 0,
    rect: null,
    stage: null,
    layers: [],
    front: -1, // index of the visible layer, -1 before the first photo
    prepared: null, // photo loaded + decoded in the back layer, waiting for its turn
    preparing: false,
    wantShow: false, // show the next photo as soon as it is ready
    timer: null,
    settleTimer: null,

    // ------------------------------------------------------------------
    // Lifecycle
    // ------------------------------------------------------------------

    start(ms) {
        this.rotateMs = Math.max(this.MIN_ROTATE_MS, ms);
        if (this.active) {
            if (this.front >= 0) this.schedule(this.rotateMs);
            return;
        }
        this.rect = document.getElementById('photos-rect');
        this.stage = document.getElementById('photo-stage');
        this.layers = Array.from(this.stage.querySelectorAll('.photo-layer'));
        this.active = true;
        this.onShow();
    },

    hide() {
        this.active = false;
        this.wantShow = false;
        clearTimeout(this.timer);
        clearTimeout(this.settleTimer);
        this.controller?.abort();
    },

    /** Called by kiosk.js when the tile becomes visible (day mode starts). */
    onShow() {
        if (!this.rect) return;
        this.wantShow = true;
        if (this.prepared) this.showPrepared();
        else this.prepare();
        this.schedule(this.RETRY_MS);
    },

    isVisible() {
        return !!(this.active && !document.hidden);
    },

    schedule(ms) {
        clearTimeout(this.timer);
        if (!this.active) return;
        this.timer = setTimeout(() => this.tick(), ms);
    },

    tick() {
        if (!this.isVisible()) return; // paused; onShow() restarts it
        this.wantShow = true;
        if (this.prepared) {
            this.showPrepared();
        } else {
            this.prepare();
        }
        // Safety net: if loading fails, try again soon (a successful change reschedules)
        this.schedule(this.RETRY_MS);
    },

    // ------------------------------------------------------------------
    // Loading
    // ------------------------------------------------------------------

    backIndex() {
        return this.front === 0 ? 1 : 0;
    },

    /** Fetch the next photo and load + decode it into the hidden layer. */
    async prepare() {
        if (!this.active || this.preparing || this.prepared || !this.layers.length) return;
        this.preparing = true;
        const controller = (this.controller = new AbortController());
        const timeout = setTimeout(() => controller.abort(), 12000);
        try {
            const res = await fetch('/api/photos/next', { cache: 'no-store', signal: controller.signal });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            if (!data.photo) {
                this.retry(data);
                return;
            }
            await this.load(this.layers[this.backIndex()], data.photo);
            this.failures = 0;
            this.prepared = data.photo;
        } catch (err) {
            if (!controller.signal.aborted) console.warn('Photo unavailable', err);
            if (this.active) this.retry(null);
        } finally {
            clearTimeout(timeout);
            this.preparing = false;
        }
        if (this.prepared && this.wantShow && this.isVisible()) this.showPrepared();
    },

    retry(data) {
        this.showStatus(data);
        const delay = data?.pending
            ? 10000
            : Math.min(300000, this.RETRY_MS * 2 ** Math.min(6, ++this.failures));
        this.schedule(delay);
    },

    async load(layer, photo) {
        const img = layer.querySelector('.photo-img');
        const backdrop = layer.querySelector('.photo-backdrop');
        img.src = photo.url;
        backdrop.src = photo.backdrop;
        await img.decode(); // rejects if the image can't be loaded
        await backdrop.decode().catch(() => {});
        this.renderCaption(layer.querySelector('.photo-caption'), photo);
    },

    /** Re-check the decode (the browser may drop bitmaps of hidden images), then crossfade. */
    async showPrepared() {
        const layer = this.layers[this.backIndex()];
        const photo = this.prepared;
        await Promise.all(Array.from(layer.querySelectorAll('img'), (img) => img.decode().catch(() => {})));
        if (this.prepared === photo && this.isVisible()) this.flip();
    },

    // ------------------------------------------------------------------
    // Showing
    // ------------------------------------------------------------------

    flip() {
        const photo = this.prepared;
        const next = this.backIndex();
        const incoming = this.layers[next];
        const outgoing = this.front >= 0 ? this.layers[this.front] : null;

        this.current = photo;
        this.applyFit(incoming, photo);
        this.layers.forEach((layer) => layer.classList.remove('is-behind'));
        if (outgoing) {
            outgoing.classList.remove('is-front');
            outgoing.classList.add('is-behind'); // stays opaque under the incoming photo
        }
        incoming.classList.add('is-front'); // fades in on top

        this.front = next;
        this.prepared = null;
        this.wantShow = false;
        this.hideStatus();

        // Once the fade is done, release the old layer and load the following photo into it
        clearTimeout(this.settleTimer);
        this.settleTimer = setTimeout(() => {
            if (outgoing) outgoing.classList.remove('is-behind');
            this.prepare();
        }, this.FADE_MS + 100);

        this.schedule(this.rotateMs);
    },

    /** Fill the tile when the shapes are close; otherwise show the whole photo over its blurred copy. */
    resize() {
        if (this.active && this.front >= 0 && this.current)
            this.applyFit(this.layers[this.front], this.current);
    },

    applyFit(layer, photo) {
        const w = this.stage.clientWidth;
        const h = this.stage.clientHeight;
        const tile = w > 0 && h > 0 ? w / h : 1.2;
        const ratio = photo.width / photo.height;
        const cover = Math.max(ratio, tile) / Math.min(ratio, tile) <= this.COVER_MAX_RATIO;
        layer.classList.toggle('photo-cover', cover);
        layer.classList.toggle('photo-contain', !cover);
    },

    renderCaption(el, photo) {
        el.textContent = '';
        if (photo.album) {
            const album = document.createElement('span');
            album.className = 'photo-album';
            album.textContent = photo.album;
            el.appendChild(album);
        }
        const when = this.formatTaken(photo.taken);
        if (when) {
            const date = document.createElement('span');
            date.className = 'photo-date';
            date.textContent = when;
            el.appendChild(date);
        }
    },

    /** '2023-06-14' -> 'June 14, 2023 · 3 years ago' */
    formatTaken(iso) {
        if (!iso) return '';
        const [y, m, d] = iso.split('-').map(Number);
        const taken = new Date(y, m - 1, d);
        if (isNaN(taken.getTime())) return '';
        const label = taken.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
        const ago = this.timeAgo(taken);
        return ago ? `${label} · ${ago}` : label;
    },

    timeAgo(taken) {
        const now = new Date();
        let months = (now.getFullYear() - taken.getFullYear()) * 12 + (now.getMonth() - taken.getMonth());
        if (now.getDate() < taken.getDate()) months -= 1;
        if (months >= 12) {
            const years = Math.floor(months / 12);
            return years === 1 ? '1 year ago' : `${years} years ago`;
        }
        if (months >= 1) return months === 1 ? '1 month ago' : `${months} months ago`;
        return '';
    },

    // ------------------------------------------------------------------
    // Status (before the first photo)
    // ------------------------------------------------------------------

    showStatus(data) {
        if (this.front >= 0) return; // keep showing the last photo instead
        const el = document.getElementById('photo-status');
        if (!el) return;
        let title = data ? 'Loading photos…' : 'Photos unavailable';
        let sub = '';
        if (data && data.loaded) {
            if (data.pending > 0) {
                title = 'Preparing photos…';
                sub = `${data.pending} photo${data.pending === 1 ? '' : 's'} to go`;
            } else {
                title = 'No photos yet';
                sub = 'Add a photo to your shared album to see it here.';
            }
        }
        el.querySelector('.photo-status-title').textContent = title;
        el.querySelector('.photo-status-sub').textContent = sub;
        el.hidden = false;
    },

    hideStatus() {
        const el = document.getElementById('photo-status');
        if (el) el.hidden = true;
    },
};
