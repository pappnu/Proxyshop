pragma ComponentBehavior: Bound
import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import qml.components

ApplicationWindow {
    id: fillingDocumentWindow

    required property SystemPalette systemPalette
    required property QtObject fillingModel
    required property QtObject pathModel

    title: "Create image filling document"
    width: 420
    height: 150
    leftPadding: 10
    topPadding: 10
    rightPadding: 10
    bottomPadding: 10
    visible: true
    color: systemPalette.window

    Settings {
        id: settings

        category: "FillingDocument"
        location: fillingDocumentWindow.pathModel.get_preferences_path("FillingDocument.ini")

        property alias windowWidth: fillingDocumentWindow.width
        property alias windowHeight: fillingDocumentWindow.height
        property alias windowX: fillingDocumentWindow.x
        property alias windowY: fillingDocumentWindow.y
        property int selectedTemplateIndex: -1
        property string referenceLayerName
    }

    Component.onCompleted: {
        if (settings.selectedTemplateIndex > -1 && settings.selectedTemplateIndex < fillingModel.template_files.length)
            fillingModel.selected_template_index = settings.selectedTemplateIndex;

        fillingModel.reference_layer_name = settings.referenceLayerName;
    }
    Component.onDestruction: {
        settings.selectedTemplateIndex = fillingModel.selected_template_index;
        settings.referenceLayerName = fillingModel.reference_layer_name;
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            SelectableText {
                Layout.fillWidth: true
                text: "Template"
                color: fillingDocumentWindow.systemPalette.text
            }

            CustomComboBox {
                Layout.fillWidth: true

                systemPalette: fillingDocumentWindow.systemPalette
                model: fillingDocumentWindow.fillingModel.template_files
                currentIndex: fillingDocumentWindow.fillingModel.selected_template_index

                onActivated: index => {
                    fillingDocumentWindow.fillingModel.selected_template_index = index;
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            SelectableText {
                Layout.fillWidth: true
                text: "Reference layer"
                color: fillingDocumentWindow.systemPalette.text
            }

            CustomTextField {
                Layout.fillWidth: true
                text: fillingDocumentWindow.fillingModel.reference_layer_name
                placeholderText: "Art Frame Tall"

                onTextEdited: {
                    fillingDocumentWindow.fillingModel.reference_layer_name = text;
                }
            }
        }

        Item {
            Layout.fillHeight: true
        }

        CustomButton {
            Layout.alignment: Qt.AlignRight

            systemPalette: fillingDocumentWindow.systemPalette
            bgColor: fillingDocumentWindow.systemPalette.button
            text: "Create"
            enabled: fillingDocumentWindow.fillingModel.template_files.length > 0 && fillingDocumentWindow.fillingModel.reference_layer_name.trim().length > 0
            onClicked: fillingDocumentWindow.fillingModel.create_filling_document()
        }
    }
}
