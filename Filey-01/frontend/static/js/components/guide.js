class Guide {
    constructor(){
        this.element = document.createElement('div');
        this.element.className = 'guide';
        this.statEls = new Map();
    }

    render(sections = [], target = null){
        this.element.textContent = '';
        this.statEls.clear();
        sections.forEach((section, index) => {
            const card = document.createElement('div');
            card.className = 'guide-section';

            const summary = document.createElement('button');
            summary.type = 'button';
            summary.className = 'guide-summary';
            summary.setAttribute('aria-haspopup', 'dialog');
            const icon = document.createElement('i');
            icon.className = `${section.icon || 'ri-information-line'} guide-icon`;
            icon.setAttribute('aria-hidden', 'true');
            const heading = document.createElement('span');
            heading.className = 'guide-heading';
            const title = document.createElement('span');
            title.className = 'guide-title';
            title.textContent = section.title || '';
            const hints = document.createElement('span');
            hints.className = 'guide-hints';
            hints.setAttribute('aria-hidden', 'true');
            (section.body || []).filter((row) => row.icon).slice(0, 3).forEach((row) => {
                const hint = document.createElement('i');
                hint.className = row.icon;
                hints.appendChild(hint);
            });
            heading.append(title, hints);
            const description = document.createElement('span');
            description.className = 'guide-description';
            description.textContent = section.description || '';
            const chevron = document.createElement('i');
            chevron.className = 'ri-arrow-right-s-line guide-chevron';
            chevron.setAttribute('aria-hidden', 'true');
            summary.append(icon, heading, description, chevron);

            const dialog = document.createElement('dialog');
            dialog.className = 'guide-dialog';
            dialog.setAttribute('aria-labelledby', `guide-dialog-title-${index}`);
            const close = document.createElement('button');
            close.type = 'button';
            close.className = 'dialog-close guide-dialog-close';
            close.setAttribute('aria-label', 'Close guide');
            close.innerHTML = '<i class="ri-close-line" aria-hidden="true"></i>';
            close.addEventListener('click', () => dialog.close());
            const dialogHeader = document.createElement('div');
            dialogHeader.className = 'guide-dialog-header';
            const dialogIcon = document.createElement('i');
            dialogIcon.className = `${section.icon || 'ri-information-line'} guide-dialog-icon`;
            dialogIcon.setAttribute('aria-hidden', 'true');
            const dialogHeading = document.createElement('div');
            const dialogTitle = document.createElement('h2');
            dialogTitle.id = `guide-dialog-title-${index}`;
            dialogTitle.textContent = section.title || '';
            const dialogDescription = document.createElement('p');
            dialogDescription.className = 'guide-dialog-description';
            dialogDescription.textContent = section.description || '';
            dialogHeading.append(dialogTitle, dialogDescription);
            dialogHeader.append(dialogIcon, dialogHeading);

            const body = document.createElement('div');
            body.className = 'guide-body';
            (section.body || []).forEach((row) => {
                const item = document.createElement('div');
                item.className = 'guide-row';
                const rowIcon = document.createElement('i');
                rowIcon.className = row.icon || 'ri-check-line';
                rowIcon.setAttribute('aria-hidden', 'true');
                const text = document.createElement('p');
                text.className = 'guide-text';
                if (row.stat){
                    const value = document.createElement('span');
                    value.dataset.stat = row.stat;
                    value.textContent = '…';
                    this.statEls.set(row.stat, value);
                    text.appendChild(value);
                } else {
                    text.textContent = row.text || '';
                }
                if (row.title){
                    const rowTitle = document.createElement('strong');
                    rowTitle.className = 'guide-row-title';
                    rowTitle.textContent = row.title;
                    text.prepend(rowTitle);
                }
                item.append(rowIcon, text);
                body.appendChild(item);
            });

            dialog.append(close, dialogHeader, body);
            summary.addEventListener('click', () => dialog.showModal());
            dialog.addEventListener('click', (event) => {
                if (event.target !== dialog) return;
                const bounds = dialog.getBoundingClientRect();
                if (event.clientX < bounds.left || event.clientX > bounds.right ||
                    event.clientY < bounds.top || event.clientY > bounds.bottom){
                    dialog.close();
                }
            });
            card.append(summary, dialog);
            this.element.appendChild(card);
        });
        if (target) target.appendChild(this.element);
        return this;
    }

    applyStats(values = {}, formatter = (value) => String(value)){
        for (const [key, element] of this.statEls){
            const value = values[key];
            if (value !== undefined){
                element.textContent = formatter(value, key);
            }
        }
        return this;
    }
}