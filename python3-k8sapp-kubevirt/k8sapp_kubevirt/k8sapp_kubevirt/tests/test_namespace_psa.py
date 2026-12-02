#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#
"""Tests for the Pod Security Admission labels on the app namespaces.

The namespaces are rendered by FluxCD from base/namespace.yaml, which is
only applied if it is listed in base/kustomization.yaml. Both files are
checked here.
"""

import os

import testtools
import yaml

from k8sapp_kubevirt.common import constants as app_constants

PSA_ENFORCE_LABEL = 'pod-security.kubernetes.io/enforce'
PSA_LEVEL = 'privileged'

# .../python3-k8sapp-kubevirt/k8sapp_kubevirt/k8sapp_kubevirt/tests/<this file>
_REPO_ROOT = os.path.abspath(os.path.join(
    os.path.dirname(__file__), '..', '..', '..', '..'))
_BASE_DIR = os.path.join(
    _REPO_ROOT, 'stx-kubevirt-app-helm', 'stx-kubevirt-app-helm',
    'fluxcd-manifests', 'base')


def _load_yaml_docs(filename):
    with open(os.path.join(_BASE_DIR, filename), encoding='utf-8') as stream:
        return [doc for doc in yaml.safe_load_all(stream) if doc]


class NamespacePSATestCase(testtools.TestCase):
    """Validate PSA labels in base/namespace.yaml."""

    def setUp(self):  # pylint: disable=invalid-name
        """Load the Namespace documents from namespace.yaml."""
        super().setUp()
        self.namespaces = {
            doc['metadata']['name']: doc
            for doc in _load_yaml_docs('namespace.yaml')
            if doc.get('kind') == 'Namespace'
        }

    def test_namespace_manifest_lists_app_namespaces(self):
        """Both app namespaces are declared in namespace.yaml."""
        self.assertEqual(
            {app_constants.HELM_NS_KUBEVIRT, app_constants.HELM_NS_CDI},
            set(self.namespaces))

    def test_kubevirt_namespace_enforces_privileged(self):
        """kubevirt needs hostPath mounts, so it must be privileged."""
        labels = self.namespaces[app_constants.HELM_NS_KUBEVIRT][
            'metadata']['labels']
        self.assertEqual(PSA_LEVEL, labels.get(PSA_ENFORCE_LABEL))

    def test_cdi_namespace_enforces_privileged(self):
        """cdi uses the same PSA level as the kubevirt namespace."""
        labels = self.namespaces[app_constants.HELM_NS_CDI][
            'metadata']['labels']
        self.assertEqual(PSA_LEVEL, labels.get(PSA_ENFORCE_LABEL))

    def test_namespace_manifest_is_in_kustomization(self):
        """Without this entry kustomize never renders the labels."""
        kustomization = _load_yaml_docs('kustomization.yaml')[0]
        self.assertIn('namespace.yaml', kustomization['resources'])
