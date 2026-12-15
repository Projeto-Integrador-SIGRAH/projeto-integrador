import {Map, TileLayer, Polyline, CircleMarker, LayerGroup, Marker, DivIcon} from 'leaflet';
import { mensagemDeErro, mostrarFeedback } from './feedback.js';
import { criarDetalheCano } from './cano_detalhe.js';

document.addEventListener('DOMContentLoaded', function() {
    // https://leafletjs.com/reference-2.0.0.html#map
    // https://leafletjs.com/reference-2.0.0.html#map-locate
    const addCanoButton = document.querySelector('#add-cano-button');
    const encanamentoLayerCheckbox = document.querySelector('#encanamento-layer-checkbox');
    const alertasLayerCheckbox = document.querySelector('#alertas-layer-checkbox');

    const canoModal = document.querySelector('#modal-cano');
    const closeButtonModal = document.querySelector('#close-button-modal');
    const form = document.querySelector("#form-cano");

    let zoomLevel = 15;
    const deltaCoords = 0.0001;
    let can_create_cano = false;

    const map = new Map('map', {
        center: [-6.11, -38.2],
        zoom: zoomLevel,
    })

    new TileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        referrerPolicy: 'no-referrer-when-downgrade',
        attribution: '&copy; <a href="http://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);

    const CORES_STATUS_CANO = {
        MANUTENCAO: '#FFD700',
        INATIVO: '#9CA3AF',
    };
    const COR_PADRAO_CANO = 'blue';
    const ESPESSURA_CANO = 6;
    const ESPESSURA_CANO_HOVER = 8;
    const QUANTIDADE_ALERTAS_RED = 5

    const RAIO_AGRUPAMENTO_METROS = 200;
    const ZOOM_REFERENCIA_AGRUPAMENTO = zoomLevel;

    const ESTILO_JUNCAO = {
        radius: 6,
        color: '#1F2937',
        weight: 2,
        fillColor: '#FFFFFF',
        fillOpacity: 1,
        interactive: false,
        className: 'cano-juncao',
    };

    const ESTILO_PONTA = {
        radius: 3,
        color: '#FFFFFF',
        weight: 1,
        fillOpacity: 1,
        interactive: false,
        className: 'cano-ponta',
    };

    const SVG_MANUTENCAO = `
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="30" height="30" aria-hidden="true">
            <circle cx="16" cy="16" r="15" fill="#FFD700" stroke="#1F2937" stroke-width="2"/>
            <g fill="none" stroke="#1F2937" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M13 13.5 L15 19.5 L12 24"/>
                <path d="M15 19.5 L18.5 22 L18.5 25"/>
                <path d="M13.8 15.5 L19.5 14 L23 21.5"/>
                <path d="M21 22.5 L25 20.5"/>
                <path d="M7 25 H25"/>
            </g>
            <circle cx="12" cy="10" r="2.4" fill="#1F2937"/>
            <path d="M9 9 Q12 5.6 15 9 Z" fill="#1F2937"/>
        </svg>`;

    const ICONE_MANUTENCAO = new DivIcon({
        html: SVG_MANUTENCAO,
        className: 'cano-marcador cano-marcador-manutencao',
        iconSize: [30, 30],
        iconAnchor: [15, 15],
    });

    const iconeAlertas = (quantidade) => new DivIcon({
        html: `<span style="
            display:flex;align-items:center;justify-content:center;
            width:26px;height:26px;border-radius:9999px;
            background:#${quantidade > QUANTIDADE_ALERTAS_RED ? 'DC2626' : 'FFD700'};color:#${quantidade > QUANTIDADE_ALERTAS_RED ? 'FFFFFF' : '000000'};border:2px solid #FFFFFF;
            box-shadow:0 1px 3px rgba(0,0,0,.4);
            font:700 12px/1 system-ui,sans-serif;">${quantidade > 99 ? '99+' : quantidade}</span>`,
        className: 'cano-marcador cano-marcador-alertas',
        iconSize: [26, 26],
        iconAnchor: [13, 13],
    });

    const canosLayer = new LayerGroup().addTo(map);
    const alertasLayer = new LayerGroup().addTo(map);
    let canosRenderizados = [];

    let clickedLatLngs = [];
    // https://leafletjs.com/reference-2.0.0.html#polyline
    let polyline_path = null;
    let polyline_coords = [];
    let polyline_to_create = [];
    let trecho_desenhado = null;

    const chavePonto = ({lat, lng}) => `${lat.toFixed(7)},${lng.toFixed(7)}`;

    const desenharPontas = (canos) => {
        const pontas = {};
        canos.forEach(({latlngs, cor}) => {
            [latlngs[0], latlngs[latlngs.length - 1]].forEach((latlng) => {
                const chave = chavePonto(latlng);
                // atribuição de coalescência nula
                pontas[chave] ??= {latlng, cores: []};
                pontas[chave].cores.push(cor);
            });
        });

        Object.values(pontas).forEach(({latlng, cores}) => {
            const estilo = cores.length > 1
                ? ESTILO_JUNCAO
                : {...ESTILO_PONTA, fillColor: cores[0]};
            new CircleMarker(latlng, estilo).addTo(canosLayer);
        });
    };

    const meioDoCano = (latlngs) => {
        let latlong = {lat: 0, lng: 0};
        let delta = {lat: (latlngs[0].lat - latlngs[latlngs.length - 1].lat), lng: (latlngs[0].lng - latlngs[latlngs.length - 1].lng)};

        latlong.lat = latlngs[0].lat - (delta.lat / 2);
        latlong.lng = latlngs[0].lng - (delta.lng / 2);

        return latlong;
    };

    const desenharMarcadorDoCano = ({latlngs, status}) => {
        if (status !== 'MANUTENCAO') {
            return;
        }
        new Marker(meioDoCano(latlngs), {
            icon: ICONE_MANUTENCAO,
            interactive: false,
            keyboard: false,
        }).addTo(canosLayer);
    };

    const raioDeAgrupamento = (zoom) =>
        RAIO_AGRUPAMENTO_METROS / Math.pow(2, zoom - ZOOM_REFERENCIA_AGRUPAMENTO);

    const produtoVetorial = (o, a, b) =>
        (a.lng - o.lng) * (b.lat - o.lat) - (a.lat - o.lat) * (b.lng - o.lng);

    // Fecho convexo (monotone chain): os vértices do polígono formado pelos alertas, em ordem.
    const fechoConvexo = (pontos) => {
        const ordenados = [...pontos].sort((a, b) => a.lng - b.lng || a.lat - b.lat);
        const metade = (lista) => {
            const casco = [];
            lista.forEach((p) => {
                while (casco.length >= 2 && produtoVetorial(casco[casco.length - 2], casco[casco.length - 1], p) <= 0) {
                    casco.pop();
                }
                casco.push(p);
            });
            casco.pop();
            return casco;
        };
        return [...metade(ordenados), ...metade([...ordenados].reverse())];
    };

    // Centro de massa do polígono (fórmula do shoelace). Com 1 ou 2 pontos,
    // ou pontos alinhados (área zero), cai na média dos pontos.
    const centroDeMassa = (pontos) => {
        const media = {
            lat: pontos.reduce((soma, p) => soma + p.lat, 0) / pontos.length,
            lng: pontos.reduce((soma, p) => soma + p.lng, 0) / pontos.length,
        };
        if (pontos.length < 3) {
            return media;
        }
        const poligono = fechoConvexo(pontos);
        let area = 0;
        let cx = 0;
        let cy = 0;
        poligono.forEach((p, i) => {
            const q = poligono[(i + 1) % poligono.length];
            const cruz = p.lng * q.lat - q.lng * p.lat;
            area += cruz;
            cx += (p.lng + q.lng) * cruz;
            cy += (p.lat + q.lat) * cruz;
        });
        if (Math.abs(area) < 1e-12) {
            return media;
        }
        area /= 2;
        return {lat: cy / (6 * area), lng: cx / (6 * area)};
    };

    const agruparAlertas = (alertas, raio) => {
        const restantes = [...alertas].sort((a, b) => b.quantidade - a.quantidade);
        const grupos = [];
        while (restantes.length > 0) {
            const semente = restantes.shift();
            const grupo = [semente];
            for (let i = restantes.length - 1; i >= 0; i--) {
                // https://leafletjs.com/reference.html#map-distance
                if (map.distance(semente.latlng, restantes[i].latlng) <= raio) {
                    grupo.push(...restantes.splice(i, 1));
                }
            }
            grupos.push(grupo);
        }
        return grupos;
    };

    const redesenharAlertas = () => {
        alertasLayer.clearLayers();
        if (!alertasLayerCheckbox.checked) {
            return;
        }
        const alertas = canosRenderizados
            .filter(({status, alertasAbertos}) => status !== 'INATIVO' && status !== 'MANUTENCAO' && alertasAbertos > 0)
            .map(({latlngs, alertasAbertos}) => ({latlng: meioDoCano(latlngs), quantidade: alertasAbertos}));

        agruparAlertas(alertas, raioDeAgrupamento(map.getZoom())).forEach((grupo) => {
            const total = grupo.reduce((soma, {quantidade}) => soma + quantidade, 0);
            const pontos = grupo.map(({latlng}) => latlng);
            const agrupado = grupo.length > 1;
            const marcador = new Marker(centroDeMassa(pontos), {
                icon: iconeAlertas(total),
                interactive: agrupado,
                keyboard: false,
            });
            if (agrupado) {
                marcador.on('click', () => map.fitBounds(pontos, {padding: [60, 60]}));
            }
            marcador.addTo(alertasLayer);
        });
    };

    const desenharCano = ({latlngs, cor, cano}) => {
        const polyline = new Polyline(latlngs, {color: cor, weight: ESPESSURA_CANO});
        polyline.on('click', () => {
            if (can_create_cano) {
                return;
            }
            detalheCano?.mostrar(cano);
        });
        polyline.on('pointerover', () => {
            polyline.setStyle({weight: ESPESSURA_CANO_HOVER});
            polyline.bringToFront();
        });
        polyline.on('pointerout', () => {
            polyline.setStyle({weight: ESPESSURA_CANO});
            polyline.bringToBack();
        });
        polyline.addTo(canosLayer);
    };

    const redesenharCanos = () => {
        canosLayer.clearLayers();
        if (encanamentoLayerCheckbox.checked) {
            canosRenderizados.forEach(desenharCano);
            desenharPontas(canosRenderizados);
            canosRenderizados.forEach(desenharMarcadorDoCano);
        }
        redesenharAlertas();
    };

    const adicionarCanos = (canos) => {
        canos.forEach((cano) => {
            const coords = JSON.parse(cano.coordenadas);
            const latlngs = coords.map(coord => ({lat: coord[0], lng: coord[1]}));
            if (latlngs.length < 2) {
                return;
            }
            polyline_coords.push(...latlngs);
            const cor = CORES_STATUS_CANO[cano.status] ?? COR_PADRAO_CANO;
            canosRenderizados.push({
                latlngs,
                cor,
                status: cano.status,
                alertasAbertos: cano.alertas_abertos ?? 0,
                cano,
            });
        });
        redesenharCanos();
    };

    const getAllCanos = async () => {
        try {
            const response = await fetch('/api/canos/');
            if (!response.ok) {
                throw new Error('Erro ao buscar os canos.');
            }
            const data = await response.json();
            canosRenderizados = [];
            adicionarCanos(Array.isArray(data) ? data : data.results);
        } catch (error) {
            console.error(error);
            mostrarFeedback('Não foi possível carregar os canos no mapa.', 'erro');
        }
    };

    getAllCanos();

    map.on('zoomend', redesenharAlertas);

    const recarregarCanos = () => {
        polyline_coords = [];
        return getAllCanos();
    };

    const detalheCano = criarDetalheCano(document.querySelector('#modal-detalhe-cano'), {
        aoSalvar: async (canoId) => {
            await recarregarCanos();
            const atualizado = canosRenderizados.find(({cano}) => String(cano.id) === String(canoId));
            if (atualizado) {
                detalheCano.mostrar(atualizado.cano);
            }
        },
        aoExcluir: () => recarregarCanos(),
    });

    document.addEventListener('alerta-salvo', () => {
        if (encanamentoLayerCheckbox.checked) {
            recarregarCanos();
        }
    });

    map.on('click', function(e) {
        if (!can_create_cano) {
            return;
        }
        const latlng = e.latlng;
        if (clickedLatLngs.length > 1) {
            clickedLatLngs.pop();
            clickedLatLngs.push(latlng);
            let delta = (deltaCoords / zoomLevel) * (map.getZoom());

            for (let i = 0; i < polyline_coords.length; i++) {
                if (Math.abs(polyline_coords[i].lat - latlng.lat) < delta && Math.abs(polyline_coords[i].lng - latlng.lng) < delta) {
                    clickedLatLngs.pop();
                    clickedLatLngs.push(polyline_coords[i]);
                    polyline_path.setLatLngs(clickedLatLngs);
                    polyline_to_create = [];
                    polyline_to_create.push(...clickedLatLngs);
                    break;
                }
            }


            polyline_coords.push(...clickedLatLngs);
            polyline_to_create = [];
            polyline_to_create.push(...clickedLatLngs);
            clickedLatLngs = [];
            polyline_path = null;
            canoModal.showModal();
            return;
        }


        clickedLatLngs.push(latlng);
        polyline_path = new Polyline(clickedLatLngs, {color: COR_PADRAO_CANO, weight: ESPESSURA_CANO})
        polyline_path.addTo(map);
        trecho_desenhado = polyline_path;
    });

    map.on('pointermove', function(e) {
        if (clickedLatLngs.length > 0 && can_create_cano) {
            let zoomMap = map.getZoom();
            let delta = (deltaCoords / zoomLevel) * (zoomMap);
            const latlng = e.latlng;
            if (clickedLatLngs.length > 1) {
                clickedLatLngs.pop();
            }

            let lag = latlng.lat;
            let lng = latlng.lng;

            for (let i = 0; i < polyline_coords.length; i++) {
                if (Math.abs(polyline_coords[i].lat - lag) < delta && Math.abs(polyline_coords[i].lng - lng) < delta) {
                    clickedLatLngs.push(polyline_coords[i]);
                    polyline_path.setLatLngs(clickedLatLngs);
                    return;
                }
            }

            clickedLatLngs.push(latlng);
            polyline_path.setLatLngs(clickedLatLngs);
        }
    });



    addCanoButton?.addEventListener('click', function() {
        can_create_cano = !can_create_cano;
        if (can_create_cano) {
            addCanoButton.classList.add('bg-red-600');
            addCanoButton.classList.remove('bg-sky-800');
            addCanoButton.classList.add('hover:bg-red-700');
            addCanoButton.classList.remove('hover:bg-sky-700');
            addCanoButton.classList.add('rotate-45');
            addCanoButton.classList.remove('rotate-0');
        } else {
            addCanoButton.classList.add('bg-sky-800');
            addCanoButton.classList.remove('bg-red-600');
            addCanoButton.classList.add('hover:bg-sky-700');
            addCanoButton.classList.remove('hover:bg-red-700');
            addCanoButton.classList.add('rotate-0');
            addCanoButton.classList.remove('rotate-45');
        }
    });

    if (new URLSearchParams(window.location.search).get("modo") === "desenho") {
        addCanoButton?.click();
    }

    encanamentoLayerCheckbox.addEventListener('change', function() {
        if (this.checked) {
            getAllCanos();
        } else {
            polyline_coords = [];
            redesenharCanos();
        }
    });

    alertasLayerCheckbox.addEventListener('change', function() {
        if (this.checked) {
            getAllCanos();
        } else {
            redesenharAlertas();
        }
    });

    closeButtonModal.addEventListener('click', function() {
        canoModal.close();
    });

    form.addEventListener("submit", async (event) => {
        if (form.dataset.method === 'PATCH') {
            return;
        }
        event.preventDefault();

        if (!form.reportValidity()) return;

        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        const coordinates = JSON.stringify(polyline_to_create.map(coord => [coord.lat, coord.lng]));
        polyline_to_create = [];
        payload.coordenadas = coordinates;

        try {
            const response = await fetch(form.action, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
                },
                body: JSON.stringify(payload),
            });

            const data = await response.json().catch(() => null);

            if (!response.ok) {
                polyline_to_create = JSON.parse(coordinates).map(([lat, lng]) => ({lat, lng}));
                mostrarFeedback(mensagemDeErro(data, 'Não foi possível cadastrar o cano.', form), 'erro');
                return;
            }

            form.reset();
            canoModal.close();
            trecho_desenhado?.remove();
            trecho_desenhado = null;
            if (data) {
                adicionarCanos([data]);
            }
            mostrarFeedback('Cano cadastrado com sucesso.');

        } catch (error) {
            console.error("Erro na requisição:", error);
            polyline_to_create = JSON.parse(coordinates).map(([lat, lng]) => ({lat, lng}));
            mostrarFeedback('Erro de comunicação com o servidor. Tente novamente.', 'erro');
        }
    });
});