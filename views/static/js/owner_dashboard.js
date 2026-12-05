(() => {
    const dataElement = document.getElementById('owner-revenue-data');
    const chart = document.getElementById('owner-revenue-chart');
    const emptyState = document.getElementById('owner-chart-empty');
    if (!dataElement || !chart || !emptyState) return;

    const points = JSON.parse(dataElement.textContent);
    const namespace = 'http://www.w3.org/2000/svg';
    const width = 760;
    const height = 250;
    const padding = { top: 16, right: 20, bottom: 36, left: 72 };
    const plotWidth = width - padding.left - padding.right;
    const plotHeight = height - padding.top - padding.bottom;
    const values = points.map((point) => Number(point.revenue) || 0);
    const maxValue = Math.max(...values);

    if (!points.length || maxValue === 0) {
        emptyState.hidden = false;
        chart.setAttribute('aria-hidden', 'true');
        return;
    }

    const make = (name, attributes, text) => {
        const element = document.createElementNS(namespace, name);
        Object.entries(attributes).forEach(([key, value]) => {
            element.setAttribute(key, value);
        });
        if (text !== undefined) element.textContent = text;
        return element;
    };
    const formatCurrency = (value) => `${Math.round(value).toLocaleString('vi-VN')} đ`;
    const scaleMax = maxValue * 1.15;

    for (let index = 0; index <= 4; index += 1) {
        const y = padding.top + (plotHeight * index) / 4;
        const amount = scaleMax * (1 - index / 4);
        chart.append(
            make('line', {
                x1: padding.left,
                x2: width - padding.right,
                y1: y,
                y2: y,
                class: 'owner-chart__grid',
            }),
            make('text', {
                x: padding.left - 10,
                y: y + 4,
                'text-anchor': 'end',
                class: 'owner-chart__axis',
            }, formatCurrency(amount)),
        );
    }

    const coordinates = points.map((point, index) => {
        const x = padding.left + (points.length === 1 ? plotWidth / 2 : (plotWidth * index) / (points.length - 1));
        const y = padding.top + plotHeight * (1 - (Number(point.revenue) || 0) / scaleMax);
        return { x, y, point };
    });

    chart.append(
        make('polyline', {
            points: coordinates.map(({ x, y }) => `${x},${y}`).join(' '),
            class: 'owner-chart__line',
        }),
    );

    coordinates.forEach(({ x, y, point }) => {
        const group = make('g', { class: 'owner-chart__point' });
        const circle = make('circle', {
            cx: x,
            cy: y,
            r: 5,
            class: 'owner-chart__dot',
        });
        circle.append(make('title', {}, `${point.label}: ${formatCurrency(point.revenue)}`));
        group.append(
            circle,
            make('text', {
                x,
                y: height - 10,
                'text-anchor': 'middle',
                class: 'owner-chart__axis',
            }, point.label),
        );
        chart.append(group);
    });
})();
