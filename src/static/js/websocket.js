export function connect(receive, status) {
    let delay = 1000,
        timer,
        watchdog,
        socket,
        stopped = false;
    function open() {
        const url = new URL('/ws', location.href);
        url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = (socket = new WebSocket(url));
        function arm() {
            clearTimeout(watchdog);
            watchdog = setTimeout(() => ws.close(), 75000);
        }
        arm();
        ws.onmessage = (event) => {
            if (ws !== socket) return;
            arm();
            const msg = JSON.parse(event.data);
            if (msg.type === 'initial') {
                delay = 1000;
                status(true);
            }
            if (msg.type !== 'heartbeat') receive(msg);
        };
        ws.onclose = () => {
            if (socket !== ws) return;
            clearTimeout(watchdog);
            status(false);
            if (!stopped) {
                timer = setTimeout(open, delay + Math.random() * 300);
                delay = Math.min(30000, delay * 2);
            }
        };
    }
    window.addEventListener('pagehide', () => {
        stopped = true;
        clearTimeout(timer);
        clearTimeout(watchdog);
        socket?.close();
    });
    window.addEventListener('pageshow', (e) => {
        if (e.persisted && stopped) {
            stopped = false;
            open();
        }
    });
    open();
}
