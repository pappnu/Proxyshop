pragma ComponentBehavior: Bound
import QtCore
import QtQml.Models
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import qml.components

ColumnLayout {
    id: root

    required property SystemPalette systemPalette
    required property AbstractListModel logModel
    required property QtObject pathModel
    required property string emojiFontFamily
    required property string monospaceFontFamily

    property bool showInfoMessages: true
    property bool showWarningMessages: true
    property bool showErrorMessages: true
    property int infoMessageCount: 0
    property int warningMessageCount: 0
    property int errorMessageCount: 0

    onShowInfoMessagesChanged: logFilter.invalidate()
    onShowWarningMessagesChanged: logFilter.invalidate()
    onShowErrorMessagesChanged: logFilter.invalidate()

    function updateMessageCounts() {
        let infoCount = 0;
        let warningCount = 0;
        let errorCount = 0;

        for (let index = 0; index < root.logModel.rowCount(); index++) {
            const severity = root.logModel.get_data(index, "severity");
            if (severity === 20)
                infoCount++;
            else if (severity === 30)
                warningCount++;
            else if (severity >= 40)
                errorCount++;
        }

        root.infoMessageCount = infoCount;
        root.warningMessageCount = warningCount;
        root.errorMessageCount = errorCount;
    }

    Component.onCompleted: root.updateMessageCounts()

    Connections {
        target: root.logModel

        function onRowsInserted() {
            root.updateMessageCounts();
        }
        function onRowsRemoved() {
            root.updateMessageCounts();
        }
        function onModelReset() {
            root.updateMessageCounts();
        }
        function onDataChanged() {
            root.updateMessageCounts();
        }
    }

    Settings {
        id: settings

        category: "Console"
        location: root.pathModel.get_preferences_path("Console.ini")

        property bool autoScroll: true
    }

    SortFilterProxyModel {
        id: filteredLogModel

        model: root.logModel
        filters: [
            FunctionFilter {
                id: logFilter

                function filter(severity: int): bool {
                    return severity < 20 || (severity === 20 && root.showInfoMessages) || (severity === 30 && root.showWarningMessages) || (severity >= 40 && root.showErrorMessages);
                }
            }
        ]
    }

    RowLayout {
        Layout.fillWidth: true

        Text {
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.topMargin: 5
            Layout.bottomMargin: 5

            text: "Log"
            color: root.systemPalette.text
        }
        CustomButton {
            systemPalette: root.systemPalette
            palette.buttonText: root.showInfoMessages ? root.systemPalette.buttonText : root.systemPalette.placeholderText
            text: `<font color="${root.showInfoMessages ? root.logModel.get_severity_color(20) : root.systemPalette.placeholderText}">INFO</font> (${root.infoMessageCount})`
            onClicked: root.showInfoMessages = !root.showInfoMessages
        }
        CustomButton {
            systemPalette: root.systemPalette
            palette.buttonText: root.showWarningMessages ? root.systemPalette.buttonText : root.systemPalette.placeholderText
            text: `<font color="${root.showWarningMessages ? root.logModel.get_severity_color(30) : root.systemPalette.placeholderText}">WARNING</font> (${root.warningMessageCount})`
            onClicked: root.showWarningMessages = !root.showWarningMessages
        }
        CustomButton {
            systemPalette: root.systemPalette
            palette.buttonText: root.showErrorMessages ? root.systemPalette.buttonText : root.systemPalette.placeholderText
            text: `<font color="${root.showErrorMessages ? root.logModel.get_severity_color(40) : root.systemPalette.placeholderText}">ERROR</font> (${root.errorMessageCount})`
            onClicked: root.showErrorMessages = !root.showErrorMessages
        }
        Item {
            Layout.fillWidth: true
        }
        CustomButton {
            Layout.alignment: Qt.AlignRight

            systemPalette: root.systemPalette
            text: `<font face="${root.emojiFontFamily}">⏬</font> Autoscroll`
            palette.buttonText: settings.autoScroll ? root.systemPalette.buttonText : root.systemPalette.placeholderText
            onClicked: settings.autoScroll = !settings.autoScroll
        }
        CustomButton {
            Layout.alignment: Qt.AlignRight

            systemPalette: root.systemPalette
            text: `<font face="${root.emojiFontFamily}">📋</font> Copy`
            onClicked: root.logModel.copy_log()
        }
    }
    ListView {
        id: logList

        readonly property var lineBreakRegex: /<br\s*\/?>/
        readonly property var htmlTagRegex: /<[^>]*>/g
        readonly property var richTextTokenRegex: /<[^>]*>|&(?:#x[\da-f]+|#\d+|[a-z][a-z0-9]+);|[^<&]+|[<&]/gi
        readonly property var richTextTagRegex: /^<\s*(\/?)\s*([a-z][\w:-]*)\b[^>]*>$/i
        readonly property var selfClosingTagRegex: /\/\s*>$/

        Layout.fillHeight: true
        Layout.fillWidth: true

        leftMargin: 0
        rightMargin: 10
        orientation: ListView.Vertical
        boundsBehavior: Flickable.StopAtBounds
        boundsMovement: Flickable.StopAtBounds
        clip: true
        highlightFollowsCurrentItem: false
        model: filteredLogModel
        delegate: RowLayout {
            id: logDelegate

            required property int index
            required property string message
            required property int severity
            required property color color
            readonly property bool isError: severity >= 40
            property bool expanded: false
            readonly property real messageLeftMargin: 5
            readonly property real collapsedTextWidth: Math.max(0, width - severityIndicator.implicitWidth - messageLeftMargin - collapseButton.implicitWidth)
            readonly property string collapsedFirstLine: message.split(logList.lineBreakRegex)[0]
            readonly property string collapsedVisibleText: collapsedFirstLine.replace(logList.htmlTagRegex, "")

            function getRichTextPrefix(sourceText: string, characterCount: int, appendEllipsis: bool): string {
                const tokens = sourceText.match(logList.richTextTokenRegex) || [];
                const openTags = [];
                const voidTags = ["br", "hr", "img", "input", "meta", "link", "wbr"];
                let result = "";
                let charactersAdded = 0;

                for (const token of tokens) {
                    if (token.startsWith("<")) {
                        if (charactersAdded >= characterCount)
                            break;

                        result += token;
                        const tagMatch = token.match(logList.richTextTagRegex);
                        if (!tagMatch)
                            continue;

                        const tagName = tagMatch[2].toLowerCase();
                        if (tagMatch[1]) {
                            const tagIndex = openTags.lastIndexOf(tagName);
                            if (tagIndex >= 0)
                                openTags.splice(tagIndex, 1);
                        } else if (!logList.selfClosingTagRegex.test(token) && !voidTags.includes(tagName)) {
                            openTags.push(tagName);
                        }
                        continue;
                    }

                    const units = token.startsWith("&") ? [token] : Array.from(token);
                    for (const unit of units) {
                        if (charactersAdded >= characterCount)
                            break;

                        result += unit;
                        charactersAdded++;
                    }
                    if (charactersAdded >= characterCount)
                        break;
                }

                const ellipsis = appendEllipsis ? "…" : "";
                return `${result}${ellipsis}${openTags.reverse().map(tag => `</${tag}>`).join("")}`;
            }

            function getCollapsedMessage(): string {
                const characters = Array.from(collapsedVisibleText);
                if (collapsedMetrics.width <= collapsedTextWidth)
                    return getRichTextPrefix(collapsedFirstLine, characters.length, false);

                const elidedText = collapsedMetrics.elidedText;
                const visiblePrefix = elidedText.endsWith("…") ? elidedText.slice(0, -1) : elidedText;
                return getRichTextPrefix(collapsedFirstLine, Array.from(visiblePrefix).length, true);
            }

            width: logList.width
            implicitHeight: messageText.implicitHeight
            spacing: 0

            TextMetrics {
                id: collapsedMetrics

                text: logDelegate.collapsedVisibleText
                font: messageText.font
                elide: Text.ElideRight
                elideWidth: logDelegate.collapsedTextWidth
            }

            Rectangle {
                id: severityIndicator

                Layout.fillHeight: true

                implicitWidth: 5
                color: logDelegate.color
            }
            SelectableText {
                id: messageText

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: logDelegate.messageLeftMargin

                color: root.systemPalette.text
                text: logDelegate.isError && !logDelegate.expanded ? logDelegate.getCollapsedMessage() : logDelegate.message
                wrapMode: logDelegate.isError && !logDelegate.expanded ? TextEdit.NoWrap : TextEdit.WordWrap
                font.family: root.monospaceFontFamily
                clip: true
            }
            CustomButton {
                id: collapseButton

                Layout.alignment: Qt.AlignRight | Qt.AlignTop
                Layout.maximumHeight: collapsedMetrics.height
                visible: logDelegate.isError

                topPadding: 0
                bottomPadding: 0
                font: messageText.font
                systemPalette: root.systemPalette
                text: logDelegate.expanded ? "▲" : "▼"
                onClicked: logDelegate.expanded = !logDelegate.expanded
            }
        }

        onCountChanged: {
            if (settings.autoScroll)
                Qt.callLater(logList.positionViewAtEnd);
        }

        ScrollBar.vertical: ScrollBar {}
    }
}
