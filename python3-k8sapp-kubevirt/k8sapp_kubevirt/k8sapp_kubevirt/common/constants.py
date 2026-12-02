# SPDX-License-Identifier: Apache-2.0
#
# Copyright (c) 2022-2026 Wind River Systems, Inc.
#
#
# All Rights Reserved.
"""  Kubevirt application predefined constants """

HELM_APP_KUBEVIRT = 'kubevirt-app'
HELM_APP_KUBEVIRT_CR = 'kubevirt.kubevirt.io/kubevirt'
HELM_APP_KUBEVIRT_CRD = 'kubevirts.kubevirt.io'
HELM_RELEASE_KUBEVIRT = 'kubevirt'
HELM_CHART_KUBEVIRT = 'kubevirt'
HELM_CHART_CDI = 'cdi'
HELM_CHART_COMPONENT_LABEL = 'app.starlingx.io/component'
HELM_CHART_COMPONENT_APPLICATION = 'application'
HELM_CHART_COMPONENT_PLATFORM = 'platform'
HELM_NS_KUBEVIRT = 'kubevirt'
HELM_RELEASE_TOOL_KIT_GROUP = 'helm.toolkit.fluxcd.io'
HELM_RELEASE_TOOL_KIT_VERSION = 'v2beta1'
HELM_RELEASE_TOOL_KIT_PLURAL = 'helmreleases'

HELM_APP_CDI = 'cdi'
HELM_APP_CDI_CR = 'cdi.cdi.kubevirt.io/cdi'
HELM_APP_CDI_CRD = 'cdis.cdi.kubevirt.io'
HELM_NS_CDI = 'cdi'
HELM_RELEASE_NS = 'kube-system'

HELM_VIRTCTL_DIR = '/var/opt/kubevirt/'
HELM_VIRTCTL_FILE_NAME = 'virtctl-v1.10.0-linux-amd64'
HELM_VIRTCTL_LINK_NAME = 'virtctl'
HELM_VIRTCTL_PATH = HELM_VIRTCTL_DIR + HELM_VIRTCTL_FILE_NAME
HELM_VIRTCTL_BIN_DIR = '/home/sysadmin/bin/'
HELM_VIRTCTL_LINK_PATH = HELM_VIRTCTL_BIN_DIR + HELM_VIRTCTL_LINK_NAME

# Resources created by a newer virt-operator that an older virt-operator
# cannot remove on its own during a downgrade.
#
# CRDs whose storage version is newer than any version known by the older
# releases, mapped to that newer version. Once it is listed in the CRD
# status.storedVersions the API server refuses any CRD update that drops it
# from spec.versions, so the older operator fails with "must remain in
# spec.versions" and the KubeVirt CR never reaches the target version.
# Deleting the CRD lets the older operator recreate it, or drop it if it
# does not know the CRD.
# - export.kubevirt.io: v1 in KubeVirt v1.10, v1beta1 up to v1.8.
# - backup.kubevirt.io: v1beta1 in KubeVirt v1.10, v1alpha1 in v1.8 and
#   absent in v1.7.
KUBEVIRT_EXPORT_CRD = 'virtualmachineexports.export.kubevirt.io'
KUBEVIRT_BACKUP_CRD = 'virtualmachinebackups.backup.kubevirt.io'
KUBEVIRT_BACKUP_TRACKER_CRD = (
    'virtualmachinebackuptrackers.backup.kubevirt.io')
KUBEVIRT_NEWER_STORAGE_CRDS = {
    KUBEVIRT_EXPORT_CRD: 'v1',
    KUBEVIRT_BACKUP_CRD: 'v1beta1',
    KUBEVIRT_BACKUP_TRACKER_CRD: 'v1beta1',
}

# The newer virt-operator recreates the resources above within seconds of
# their deletion, so it must be stopped first. The target chart recreates
# the Deployment with the older operator image when the downgrade applies.
KUBEVIRT_OPERATOR_DEPLOYMENT = 'virt-operator'
KUBEVIRT_OPERATOR_POD_SELECTOR = 'kubevirt.io=virt-operator'
KUBEVIRT_OPERATOR_STOP_TIMEOUT = 120  # seconds

# Validating webhook served by virt-operator with failurePolicy Fail. While
# no operator pod is ready, every update of the KubeVirt CR is rejected, so
# the target chart cannot patch the CR. The older operator recreates it.
KUBEVIRT_OPERATOR_WEBHOOK = 'virt-operator-validator'

# The newer virt-operator always deploys virt-exportproxy; the older one
# only with the VMExport feature gate. The older operator deletes the
# Deployment but never PodDisruptionBudgets, so this one is left behind.
KUBEVIRT_EXPORTPROXY_PDB = 'virt-exportproxy-pdb'

# Secrets managed by the newer virt-operator that are not listed in the
# resourceNames of the older virt-operator Role. The older operator is
# forbidden to delete them, which leaves the KubeVirt CR degraded.
KUBEVIRT_NEWER_ONLY_SECRETS = [
    'kubevirt-backup-ca',
    'kubevirt-virt-handler-monitoring-client-certs',
    'kubevirt-virt-template-api-certs',
    'kubevirt-virt-template-webhook-certs',
    'kubevirt-virt-template-controller-metrics-certs',
]

CDI_CERTIFICATE_ROTATE_CA_DURATION = '8760h'
CDI_CERTIFICATE_ROTATE_CA_RENEW_BEFORE = '4380h'
CDI_CERTIFICATE_ROTATE_SERVER_DURATION = '1440h'
CDI_CERTIFICATE_ROTATE_SERVER_RENEW_BEFORE = '840h'
CDI_CERTIFICATE_ROTATE_CLIENT_DURATION = '1440h'
CDI_CERTIFICATE_ROTATE_CLIENT_RENEW_BEFORE = '840h'
KUBEVIRT_CERTIFICATE_ROTATE_CA_DURATION = '1440h'
KUBEVIRT_CERTIFICATE_ROTATE_CA_RENEW_BEFORE = '720h'
KUBEVIRT_CERTIFICATE_ROTATE_SERVER_DURATION = '1440h'
KUBEVIRT_CERTIFICATE_ROTATE_SERVER_RENEW_BEFORE = '720h'
