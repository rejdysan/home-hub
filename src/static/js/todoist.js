import { $, node, text } from './constants.js';
import { isKiosk, rotatePages } from './kiosk.js';

let pageTimer;

export function stopTaskPages() {
    clearInterval(pageTimer);
}

// Measure only on new data or resize. Let each project advance independently
// and keep wrapped task names together on the same page.
export function layoutTaskPages() {
    stopTaskPages();
    const lists = [...$('task-lists').querySelectorAll('.project')];
    for (const section of lists) {
        for (const row of section.querySelectorAll('.task')) row.hidden = false;
    }
    const pagers = lists.map((section) => {
        const position = section.querySelector('.position');
        const list = section.querySelector('.task-scroll');
        const height = list.getBoundingClientRect().height;
        let used = 0;
        const pages = [[]];
        for (const row of list.querySelectorAll('.task')) {
            const size = row.getBoundingClientRect().height;
            if (used > 0 && used + size > height + 0.25) {
                pages.push([]);
                used = 0;
            }
            pages.at(-1).push(row);
            used += size;
        }
        let previous;
        return {
            count: pages.length,
            show(i) {
                if (previous === undefined) {
                    for (const page of pages.slice(1)) for (const row of page) row.hidden = true;
                } else {
                    for (const row of pages[previous]) row.hidden = true;
                    for (const row of pages[i]) row.hidden = false;
                }
                previous = i;
                text(position, pages.length > 1 ? i + 1 + ' / ' + pages.length : '');
            },
        };
    });
    pageTimer = rotatePages(pagers);
}

export function renderTasks(data) {
    const host = $('task-lists');
    const sections = [];
    for (const project of data?.projects || []) {
        const section = node('div', 'project');
        const items = project.tasks || [];
        const failed = data.failed?.includes(project.id);
        section.append(node('h3', '', project.name + '  ·  ' + (failed ? 'Stale' : items.length)));
        if (isKiosk) section.querySelector('h3').append(node('small', 'position'));
        const list = node('div', 'task-scroll');
        for (const task of items) {
            const row = node('div', 'task', task.content);
            row.dataset.priority = task.priority;
            list.append(row);
        }
        if (!items.length) list.append(node('p', 'empty', failed ? 'Tasks unavailable' : 'All caught up'));
        section.append(list);
        sections.push(section);
    }
    host.replaceChildren(...(sections.length ? sections : [node('p', 'empty', 'No task lists available')]));
    if (isKiosk) layoutTaskPages();
}
