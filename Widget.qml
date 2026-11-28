// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    visible: true
    width: 420; height: 760
    minimumWidth: 350; minimumHeight: 645
    color: 'transparent'
    title: 'Webnerd System Monitor'
    flags: Qt.Window | Qt.FramelessWindowHint | (monitor.config.alwaysTop ? Qt.WindowStaysOnTopHint : 0)
    property bool english: monitor.config.language === 'en'
    function tr(pt, en) { return english ? en : pt }
    function percent(value) { return value === null || value === undefined ? '—' : Number(value).toFixed(1) + ' %' }
    function temperature(value) { return value == null ? '—' : Number(value).toFixed(0) + ' °C' }
    function sensorReason(code) {
        if (code === 'not_windows') return tr('Disponível em computadores Windows com sensores compatíveis.', 'Available on Windows computers with supported sensors.')
        if (code === 'lhm_not_running') return tr('Temperatura CPU: requer LibreHardwareMonitor aberto e sensores acessíveis.', 'CPU temperature requires LibreHardwareMonitor running with accessible sensors.')
        if (code === 'lhm_unavailable') return tr('LibreHardwareMonitor não disponibilizou sensores WMI. Confirma a opção WMI, versão e permissões.', 'LibreHardwareMonitor did not provide WMI sensors. Check its WMI setting, version and permissions.')
        if (code === 'read_error') return tr('A leitura falhou; os valores anteriores não foram mantidos.', 'Reading failed; previous values were cleared.')
        return tr('O driver ou o hardware não fornece este sensor.', 'The driver or hardware does not provide this sensor.')
    }
    function configure() { preferences.draft = Object.assign({}, monitor.config); preferences.open() }

    Rectangle {
        anchors.fill: parent
        radius: 16
        color: Qt.rgba(0.055, 0.085, 0.13, monitor.background / 100)
        border.color: '#42516a'; border.width: 1
    }

    component Card: Rectangle {
        property string heading
        property string value
        property string detail
        property string helpText: detail
        property color tint: '#56d8c5'
        property real amount: -1
        HoverHandler { id: cardHover }
        ToolTip.visible: cardHover.hovered && helpText.length > 0
        ToolTip.text: helpText
        ToolTip.delay: 600
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 60
        Layout.maximumHeight: 85
        implicitHeight: 85
        radius: 10
        color: Qt.rgba(0.12, 0.17, 0.24, monitor.background / 100)
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 7; spacing: 2
            RowLayout {
                Layout.fillWidth: true
                Label { text: heading; color: '#eff4fb'; font.bold: true; Layout.fillWidth: true; Layout.minimumWidth: 0; elide: Text.ElideRight }
                Label { text: value; color: tint; font.pixelSize: 19; font.bold: true }
            }
            Rectangle {
                Layout.fillWidth: true; height: 4; radius: 2; color: '#354258'
                visible: amount >= 0
                Rectangle { width: parent.width * Math.max(0, Math.min(100, amount)) / 100; height: 4; radius: 2; color: tint }
            }
            Label { text: detail; color: '#b4c1d4'; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true }
        }
    }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Item {
                Layout.fillWidth: true; implicitHeight: 45
                Column {
                    Label { text: 'WEBNERD.PT'; color: '#56d8c5'; font.bold: true; font.letterSpacing: 2 }
                    Label { text: 'System Monitor'; color: '#f1f5fc'; font.pixelSize: 21; font.bold: true }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.SizeAllCursor; onPressed: root.startSystemMove() }
            }
            ToolButton { text: '⋮'; palette.buttonText: '#f1f5fc'; onClicked: actions.open() }
        }
        Item {
            id: dashboard
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: (monitor.config.showGpu || monitor.config.showTemperatures) ? 508 : 442
            ColumnLayout {
                anchors.fill: parent; spacing: 6
                Card {
                    visible: monitor.config.showCpu
                    heading: 'CPU'; value: root.percent(monitor.metrics.cpu)
                    amount: monitor.metrics.cpu == null ? -1 : monitor.metrics.cpu
                    detail: root.tr('Utilização do processador', 'Processor usage')
                }
                Card {
                    visible: monitor.config.showRam
                    heading: 'RAM'; value: root.percent(monitor.metrics.ram); tint: '#8aa8ff'
                    amount: monitor.metrics.ram == null ? -1 : monitor.metrics.ram
                    detail: monitor.metrics.ramText
                }
                RowLayout {
                    visible: monitor.config.showGpu || monitor.config.showTemperatures
                    Layout.fillWidth: true; Layout.fillHeight: true
                    Layout.minimumHeight: 60; Layout.maximumHeight: 85; spacing: 6
                    Card {
                        visible: monitor.config.showGpu
                        heading: 'GPU'
                        value: root.percent(monitor.sensorData.gpuLoad)
                        amount: monitor.sensorData.gpuLoad == null ? -1 : monitor.sensorData.gpuLoad
                        tint: '#d5a3ff'
                        detail: monitor.sensorData.gpuName || root.tr('Indisponível', 'Unavailable')
                        helpText: (monitor.sensorData.gpuName || root.tr('GPU: driver NVIDIA ou sensores LibreHardwareMonitor indisponíveis.', 'GPU: NVIDIA driver or LibreHardwareMonitor sensors unavailable.'))
                                  + '\n' + (monitor.sensorData.gpuMemory || '')
                                  + '\n' + root.tr('Fonte: ', 'Source: ') + (monitor.sensorData.gpuSource || '—')
                    }
                    Card {
                        visible: monitor.config.showTemperatures
                        heading: 'CPU °C'
                        value: root.temperature(monitor.sensorData.cpuTemp)
                        tint: '#ffb68a'
                        detail: 'CPU · GPU ' + root.temperature(monitor.sensorData.gpuTemp)
                        helpText: 'CPU: ' + root.temperature(monitor.sensorData.cpuTemp)
                                  + '\nGPU: ' + root.temperature(monitor.sensorData.gpuTemp)
                                  + '\n' + root.tr('Armazenamento detetado: ', 'Detected storage: ') + root.temperature(monitor.sensorData.diskTemp)
                                  + '\n' + (monitor.sensorData.cpuSensor || root.sensorReason(monitor.sensorData.reason))
                    }
                }
                Card {
                    visible: monitor.config.showDisk
                    heading: root.tr('Disco ', 'Drive ') + (monitor.metrics.diskPath || '—'); value: root.percent(monitor.metrics.disk); tint: '#e9bb70'
                    amount: monitor.metrics.disk == null ? -1 : monitor.metrics.disk
                    detail: root.tr('Utilizado: ', 'Used: ') + monitor.metrics.diskText
                }
                Card {
                    visible: monitor.config.showNetwork
                    Layout.maximumHeight: 94
                    implicitHeight: 94
                    heading: root.tr('Rede', 'Network'); value: '↓ ' + monitor.metrics.download
                    detail: '↑ ' + monitor.metrics.upload + '  ·  ' + monitor.metrics.interface
                }
                Rectangle {
                    visible: monitor.config.showCharts && (monitor.config.showCpu || monitor.config.showRam)
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 65; Layout.maximumHeight: 112; implicitHeight: 112; radius: 10
                    color: Qt.rgba(0.12, 0.17, 0.24, monitor.background / 100)
                    Label {
                        x: 12; y: 8
                        text: root.tr('Últimos 5 min · CPU / RAM', 'Last 5 min · CPU / RAM')
                        color: '#b4c1d4'; font.pixelSize: 11
                    }
                    Canvas {
                        id: chart
                        anchors.fill: parent; anchors.margins: 12; anchors.topMargin: 30
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        Connections { target: monitor; function onChanged() { chart.requestPaint() } }
                        onPaint: {
                            let ctx = getContext('2d'); ctx.clearRect(0, 0, width, height)
                            ctx.strokeStyle = '#354258'; ctx.lineWidth = 1
                            for (let y of [0, height / 2, height]) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke() }
                            let data = monitor.samples
                            if (!data.length) return
                            let end = data[data.length - 1].t
                            for (let key of ['cpu', 'ram']) {
                                if (key === 'cpu' && !monitor.config.showCpu || key === 'ram' && !monitor.config.showRam) continue
                                ctx.beginPath(); ctx.lineWidth = 2; ctx.strokeStyle = key === 'cpu' ? '#56d8c5' : '#8aa8ff'
                                let started = false
                                for (let sample of data) {
                                    if (sample[key] === null || sample[key] === undefined) { started = false; continue }
                                    let px = width * (1 - (end - sample.t) / 300)
                                    let py = height * (1 - sample[key] / 100)
                                    if (started) ctx.lineTo(px, py); else ctx.moveTo(px, py)
                                    started = true
                                }
                                ctx.stroke()
                            }
                        }
                    }
                }
                Rectangle {
                    visible: monitor.config.showNetwork && monitor.config.showNetworkChart
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 85; Layout.maximumHeight: 138; implicitHeight: 138; radius: 10
                    color: Qt.rgba(0.12, 0.17, 0.24, monitor.background / 100)
                    Label {
                        x: 12; y: 8
                        text: root.tr('Rede · últimos 5 min', 'Network · last 5 min')
                        color: '#b4c1d4'; font.pixelSize: 11
                    }
                    Label {
                        id: networkScale
                        anchors.right: parent.right; anchors.rightMargin: 12; y: 8
                        text: '—'; color: '#b4c1d4'; font.pixelSize: 10
                    }
                    Canvas {
                        id: networkChart
                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                        anchors.topMargin: 32; anchors.bottomMargin: 30
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        onVisibleChanged: requestPaint()
                        function rateLabel(value) {
                            let units = ['B/s', 'KiB/s', 'MiB/s', 'GiB/s']; let unit = 0
                            while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit++ }
                            return value.toFixed(1) + ' ' + units[unit]
                        }
                        Connections { target: monitor; function onChanged() { networkChart.requestPaint() } }
                        onPaint: {
                            let ctx = getContext('2d'); ctx.clearRect(0, 0, width, height)
                            ctx.strokeStyle = '#354258'; ctx.lineWidth = 1
                            for (let y of [0, height / 2, height]) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke() }
                            let data = monitor.samples
                            let top = 1; let valid = false
                            for (let sample of data) {
                                for (let key of ['receivedRate', 'sentRate']) {
                                    if (sample[key] != null) { valid = true; top = Math.max(top, sample[key]) }
                                }
                            }
                            top *= 1.1
                            networkScale.text = valid ? rateLabel(top) : '—'
                            if (!data.length) return
                            let end = data[data.length - 1].t
                            for (let key of ['receivedRate', 'sentRate']) {
                                ctx.beginPath(); ctx.lineWidth = 2
                                ctx.strokeStyle = key === 'receivedRate' ? '#56d8c5' : '#8aa8ff'
                                let started = false
                                for (let sample of data) {
                                    if (sample[key] == null) { started = false; continue }
                                    let px = width * (1 - (end - sample.t) / 300)
                                    let py = height * (1 - sample[key] / top)
                                    if (started) ctx.lineTo(px, py); else ctx.moveTo(px, py)
                                    started = true
                                }
                                ctx.stroke()
                            }
                        }
                    }
                    Row {
                        x: 12; anchors.bottom: parent.bottom; anchors.bottomMargin: 9; spacing: 18
                        Label { text: root.tr('↓ Receção', '↓ Receive'); color: '#56d8c5'; font.pixelSize: 11 }
                        Label { text: root.tr('↑ Envio', '↑ Send'); color: '#8aa8ff'; font.pixelSize: 11 }
                    }
                }
                Label {
                    text: root.tr('Tempo de atividade: ', 'Uptime: ') + monitor.metrics.uptime
                    color: '#d1dbea'; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight
                }
            }
        }
        Label {
            text: monitor.metrics.error || root.tr('Atualizado às ', 'Updated at ') + monitor.metrics.clock
            color: monitor.metrics.error ? '#ffb4ab' : '#a7b7cf'
            font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.Wrap
        }
        Label { text: 'Webnerd.pt · ' + monitor.version; color: '#8a9db7'; font.pixelSize: 11 }
    }

    MouseArea {
        anchors.right: parent.right; anchors.bottom: parent.bottom; width: 18; height: 18
        cursorShape: Qt.SizeFDiagCursor
        onPressed: root.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
    }
    Menu {
        id: actions
        x: root.width - width - 16; y: 55
        MenuItem { text: root.tr('Configurações', 'Settings'); onTriggered: root.configure() }
        MenuItem { text: root.tr('Sobre e projeto', 'About and project'); onTriggered: about.open() }
        MenuSeparator {}
        MenuItem { text: root.tr('Sair', 'Quit'); onTriggered: Qt.quit() }
    }

    Dialog {
        id: preferences
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(410, root.width - 24); height: Math.min(650, root.height - 30)
        modal: true
        title: root.tr('Configurações', 'Settings')
        closePolicy: Popup.CloseOnEscape
        property var draft: ({})
        onClosed: monitor.discard()
        contentItem: ScrollView {
            clip: true; contentWidth: availableWidth
            ColumnLayout {
                width: parent.width; spacing: 8
                Label { text: root.tr('Idioma', 'Language') }
                ComboBox {
                    model: ['Português', 'English']; Layout.fillWidth: true
                    currentIndex: preferences.draft.language === 'en' ? 1 : 0
                    onActivated: preferences.draft.language = currentIndex === 1 ? 'en' : 'pt'
                }
                Label { text: root.tr('Atualização (segundos)', 'Refresh (seconds)') }
                SpinBox { from: 1; to: 60; value: preferences.draft.interval || 1; onValueModified: preferences.draft.interval = value }
                Label { text: root.tr('Opacidade do fundo: ', 'Background opacity: ') + Math.round(opacityControl.value) + ' %' }
                Slider {
                    id: opacityControl
                    Layout.fillWidth: true; from: 20; to: 100; stepSize: 1
                    value: preferences.draft.background || 90
                    onMoved: { preferences.draft.background = Math.round(value); monitor.preview(Math.round(value)) }
                }
                CheckBox { text: root.tr('Sempre no topo', 'Always on top'); checked: !!preferences.draft.alwaysTop; onToggled: preferences.draft.alwaysTop = checked }
                CheckBox { text: 'CPU'; checked: !!preferences.draft.showCpu; onToggled: preferences.draft.showCpu = checked }
                CheckBox { text: 'RAM'; checked: !!preferences.draft.showRam; onToggled: preferences.draft.showRam = checked }
                CheckBox { text: 'GPU'; checked: !!preferences.draft.showGpu; onToggled: preferences.draft.showGpu = checked }
                CheckBox { text: root.tr('Temperaturas', 'Temperatures'); checked: !!preferences.draft.showTemperatures; onToggled: preferences.draft.showTemperatures = checked }
                CheckBox { text: root.tr('Ler LibreHardwareMonitor (se aberto)', 'Read LibreHardwareMonitor (if running)'); checked: !!preferences.draft.useLhm; onToggled: preferences.draft.useLhm = checked }
                Label {
                    text: root.tr('Sensores a cada 10 s. NVIDIA: driver existente. CPU/AMD/Intel: LibreHardwareMonitor opcional. Nenhum driver é instalado.', 'Sensors every 10 s. NVIDIA: existing driver. CPU/AMD/Intel: optional LibreHardwareMonitor. No drivers are installed.')
                    wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 11
                }
                CheckBox { text: root.tr('Disco', 'Disk'); checked: !!preferences.draft.showDisk; onToggled: preferences.draft.showDisk = checked }
                Label { text: root.tr('Disco a monitorizar', 'Monitored drive') }
                ComboBox {
                    id: driveSelector
                    Layout.fillWidth: true
                    textRole: 'label'; valueRole: 'path'
                    model: {
                        let items = [{label: root.tr('Automático · disco do Windows', 'Automatic · Windows drive'), path: ''}]
                        for (let drive of (monitor.metrics.drives || [])) items.push(drive)
                        let saved = preferences.draft.diskPath || ''
                        if (saved && !items.some(item => item.path === saved))
                            items.push({label: saved + root.tr(' · indisponível', ' · unavailable'), path: saved})
                        return items
                    }
                    currentIndex: {
                        let wanted = preferences.draft.diskPath || ''
                        for (let i = 0; i < model.length; i++) if (model[i].path === wanted) return i
                        return 0
                    }
                    onActivated: preferences.draft.diskPath = currentValue
                }
                CheckBox { text: root.tr('Rede', 'Network'); checked: !!preferences.draft.showNetwork; onToggled: preferences.draft.showNetwork = checked }
                CheckBox { text: root.tr('Gráficos CPU/RAM', 'CPU/RAM charts'); checked: !!preferences.draft.showCharts; onToggled: preferences.draft.showCharts = checked }
                CheckBox { text: root.tr('Gráfico de rede', 'Network chart'); checked: !!preferences.draft.showNetworkChart; onToggled: preferences.draft.showNetworkChart = checked }
                Label { text: root.tr('Interface de rede (vazia = automática)', 'Network adapter (empty = automatic)'); wrapMode: Text.Wrap; Layout.fillWidth: true }
                TextField { text: preferences.draft.interface || ''; Layout.fillWidth: true; onTextEdited: preferences.draft.interface = text }
                Label {
                    text: root.tr('Automático: primeira interface ativa elegível. Seleciona o nome exato para escolher outra.', 'Automatic: first eligible active adapter. Enter its exact name to choose another.')
                    wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 11
                }
                Label { id: saveError; color: '#b3261e'; visible: text.length > 0; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
        }
        footer: DialogButtonBox {
            Button { text: root.tr('Cancelar', 'Cancel'); onClicked: preferences.close() }
            Button { text: root.tr('Aplicar', 'Apply'); onClicked: monitor.apply(preferences.draft) }
            Button { text: 'OK'; onClicked: { if (monitor.apply(preferences.draft)) preferences.close() } }
        }
        Connections { target: monitor; function onErrorOccurred(message) { saveError.text = message } }
        onOpened: saveError.text = ''
    }

    Dialog {
        id: about
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(410, root.width - 24); height: Math.min(550, root.height - 30)
        modal: true
        title: root.tr('Sobre e projeto', 'About and project')
        standardButtons: Dialog.Close
        contentItem: ScrollView {
            clip: true; contentWidth: availableWidth
            ColumnLayout {
                width: parent.width; spacing: 12
                Label { text: 'Webnerd System Monitor'; font.bold: true; font.pixelSize: 18; wrapMode: Text.Wrap; Layout.fillWidth: true }
                Label { text: root.tr('Versão ', 'Version ') + monitor.version }
                Label { text: 'Joaquim Venâncio · Webnerd.pt'; wrapMode: Text.Wrap; Layout.fillWidth: true }
                Label { text: 'Copyright © 2026 Webnerd.pt\nGPL-3.0-or-later'; wrapMode: Text.Wrap; Layout.fillWidth: true }
                Label {
                    text: root.tr('Widget local para Windows. Sem telemetria remota, conta ou serviço externo obrigatório. As métricas são do sistema onde a aplicação está a executar.', 'Local Windows widget. No remote telemetry, account or mandatory external service. Metrics belong to the system running the application.')
                    wrapMode: Text.Wrap; Layout.fillWidth: true
                }
                Label {
                    text: root.tr('Pré-visualização: GPU/temperaturas dependem dos sensores e drivers. Serviços de IA, atalhos globais e arranque automático ainda não estão implementados.', 'Preview: GPU/temperatures depend on sensors and drivers. AI services, global shortcuts and automatic startup are not implemented yet.')
                    wrapMode: Text.Wrap; Layout.fillWidth: true
                }
                Button { text: root.tr('Site oficial', 'Official website'); onClicked: monitor.openLink('site') }
                Button { text: root.tr('Portefólio do autor', 'Author portfolio'); onClicked: monitor.openLink('portfolio') }
                Button { text: 'Blog'; onClicked: monitor.openLink('blog') }
                Button { text: root.tr('Repositório (privado)', 'Repository (private)'); onClicked: monitor.openLink('project') }
            }
        }
    }
}
