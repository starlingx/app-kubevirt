#
# Copyright (c) 2026 Wind River Systems, Inc.
#
# SPDX-License-Identifier: Apache-2.0
#
"""Tests for pre_downgrade and _get_active_vmis.

Covers VMI blocking logic before downgrade and
the cleanup of the resources the older release cannot handle.
"""

from unittest.mock import MagicMock
from unittest.mock import patch

from sysinv.helm.lifecycle_constants import LifecycleConstants

from k8sapp_kubevirt.common import constants
from k8sapp_kubevirt.lifecycle.lifecycle_kubevirt import \
    KubeVirtAppLifecycleOperator
from k8sapp_kubevirt.tests.lifecycle_base import LifecycleTestBase


class TestPreDowngrade(LifecycleTestBase):
    """Tests for pre_downgrade method.

    Validates VMI checks before allowing downgrade.
    """

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=[],
    )
    def test_pre_downgrade_no_active_vmis(
        self, _mock_vmis
    ):
        """Verify pre_downgrade passes with no VMIs."""
        self.operator._kube = KubeFake()
        hook_info = MagicMock()
        hook_info.extra = {
            LifecycleConstants.FROM_APP_VERSION: '1.2',
            LifecycleConstants.TO_APP_VERSION: '1.1',
        }
        self.operator.pre_downgrade(hook_info)

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=['default/test-vm'],
    )
    def test_pre_downgrade_active_vmis_raises(
        self, _mock_vmis
    ):
        """Verify pre_downgrade raises with active VMIs."""
        hook_info = MagicMock()
        hook_info.extra = {
            LifecycleConstants.FROM_APP_VERSION: '1.2',
            LifecycleConstants.TO_APP_VERSION: '1.1',
        }
        with self.assertRaises(RuntimeError) as ctx:
            self.operator.pre_downgrade(hook_info)
        self.assertIn(
            'Cannot downgrade', str(ctx.exception)
        )
        self.assertIn(
            'default/test-vm', str(ctx.exception)
        )

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=['ns1/vm1', 'ns2/vm2'],
    )
    def test_pre_downgrade_multiple_active_vmis(
        self, _mock_vmis
    ):
        """Verify all active VMIs listed in error."""
        hook_info = MagicMock()
        hook_info.extra = {
            LifecycleConstants.FROM_APP_VERSION: '2.0',
            LifecycleConstants.TO_APP_VERSION: '1.0',
        }
        with self.assertRaises(RuntimeError) as ctx:
            self.operator.pre_downgrade(hook_info)
        self.assertIn('ns1/vm1', str(ctx.exception))
        self.assertIn('ns2/vm2', str(ctx.exception))


class TestGetActiveVmis(LifecycleTestBase):
    """Tests for _get_active_vmis method.

    Validates parsing of kubectl output to identify
    active VMI instances by phase.
    """

    def test_empty_stdout_returns_empty(self):
        """Verify empty kubectl output returns []."""
        self.mock_cutils.trycmd.return_value = ('', '')
        result = self.operator._get_active_vmis()
        self.assertEqual(result, [])

    def test_none_stdout_returns_empty(self):
        """Verify None stdout returns []."""
        self.mock_cutils.trycmd.return_value = (None, '')
        result = self.operator._get_active_vmis()
        self.assertEqual(result, [])

    def test_whitespace_only_returns_empty(self):
        """Verify whitespace-only stdout returns []."""
        self.mock_cutils.trycmd.return_value = (
            '   \n  ', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, [])

    def test_running_vmi_detected(self):
        """Verify Running VMI is detected as active."""
        self.mock_cutils.trycmd.return_value = (
            'default/my-vm=Running\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, ['default/my-vm'])

    def test_scheduling_vmi_detected(self):
        """Verify Scheduling VMI is detected."""
        self.mock_cutils.trycmd.return_value = (
            'ns1/vm1=Scheduling\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, ['ns1/vm1'])

    def test_scheduled_vmi_detected(self):
        """Verify Scheduled VMI is detected."""
        self.mock_cutils.trycmd.return_value = (
            'ns1/vm1=Scheduled\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, ['ns1/vm1'])

    def test_succeeded_vmi_not_active(self):
        """Verify Succeeded VMI is not active."""
        self.mock_cutils.trycmd.return_value = (
            'ns1/vm1=Succeeded\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, [])

    def test_failed_vmi_not_active(self):
        """Verify Failed VMI is not active."""
        self.mock_cutils.trycmd.return_value = (
            'ns1/vm1=Failed\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, [])

    def test_multiple_vmis_mixed_phases(self):
        """Verify mixed phases filter correctly."""
        self.mock_cutils.trycmd.return_value = (
            'ns1/vm1=Running\n'
            'ns2/vm2=Failed\n'
            'ns3/vm3=Scheduling\n',
            '',
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(
            result, ['ns1/vm1', 'ns3/vm3']
        )

    def test_blank_lines_skipped(self):
        """Verify blank lines in output are skipped."""
        self.mock_cutils.trycmd.return_value = (
            '\nns1/vm1=Running\n\n\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, ['ns1/vm1'])

    def test_line_without_equals_skipped(self):
        """Verify lines without = are skipped."""
        self.mock_cutils.trycmd.return_value = (
            'garbage-line\nns1/vm1=Running\n', ''
        )
        result = self.operator._get_active_vmis()
        self.assertEqual(result, ['ns1/vm1'])


class KubeFake(object):  # pylint: disable=useless-object-inheritance
    """Fake sysinv KubeOperator recording calls as (method, *args).

    :param exports: 'namespace/name' lines of the export CRD objects
    :param stored_versions: export CRD storedVersions ('' = CRD absent)
    :param hr_suspend: spec.suspend read back from the HelmRelease
    :param objects: {crd: 'namespace/name' lines} for other CRDs
    :param stored: {crd: storedVersions} for other CRDs
    :param secrets: {secret name: helm release label} in kube-system
    :param fail: KubeOperator methods that raise
    :param pods: successive answers of the operator pod query
    """

    def __init__(self, exports='', stored_versions='', hr_suspend=True,
                 objects=None, stored=None, secrets=None, fail=(),
                 pods=None):
        self.objects = {constants.KUBEVIRT_EXPORT_CRD: exports}
        self.objects.update(objects or {})
        self.stored = {constants.KUBEVIRT_EXPORT_CRD: stored_versions}
        self.stored.update(stored or {})
        self.hr_suspend = hr_suspend
        self.secrets = secrets or {}
        self.fail = fail
        self.pods = iter(pods or [])
        self.calls = []

    def __getattr__(self, method):
        def call(*args):
            self.calls.append((method,) + args)
            if method in self.fail:
                raise RuntimeError(f'{method} failed')
            return self._answer(method, args)
        return call

    def _answer(self, method, args):  # pylint: disable=too-many-return-statements
        if method == 'get_custom_resource' and 'helmreleases' in args:
            return {'spec': {'suspend': self.hr_suspend}}
        if method == 'get_custom_resource_definition':
            versions = self.stored.get(args[0], '').split()
            if not versions or ('delete_custom_resource_definition',
                                args[0]) in self.calls:
                return None
            crd = MagicMock()
            crd.spec.names.plural, crd.spec.group = args[0].split('.', 1)
            crd.spec.versions = [MagicMock(storage=True)]
            crd.spec.versions[0].name = versions[-1]
            crd.status.stored_versions = versions
            return crd
        if method == 'list_custom_resources':
            crd = f'{args[2]}.{args[0]}'
            return [{'metadata': {'namespace': o.split('/')[0],
                                  'name': o.split('/')[1]}}
                    for o in self.objects.get(crd, '').split()]
        if method == 'kube_get_pods_by_selector':
            return next(self.pods, [])
        if method == 'kube_list_secret':
            secrets = [MagicMock() for _ in self.secrets]
            for secret, (name, release) in zip(secrets, self.secrets.items()):
                secret.metadata.name = name
                secret.metadata.labels = {'owner': 'helm', 'name': release}
            return secrets
        return None

    def index(self, *words):
        """Return the index of the first call containing all words."""
        for i, call in enumerate(self.calls):
            if all(w in call for w in words):
                return i
        return -1

    def deleted(self, kind):
        """Return the names deleted for a given kind, in call order."""
        names = []
        for call in self.calls:
            if call[0] == 'delete_custom_resource_definition' and kind == 'crd':
                names.append(call[1])
            elif call[0] == 'kube_delete_secret' and kind == 'secret':
                names.append(call[1])
            elif call[0] == 'kube_delete_validating_webhook_configuration' \
                    and kind == 'validatingwebhookconfiguration':
                names.append(call[1])
            elif call[0] == 'delete_custom_resource' and kind in call:
                names.append(call[-1])
        return names


class KubeTestBase(LifecycleTestBase):
    """Base for the tests of the cleanup done with KubeOperator."""

    def setUp(self):
        """Use an empty fake cluster and do not sleep while waiting."""
        super().setUp()
        patch('k8sapp_kubevirt.lifecycle.lifecycle_kubevirt.time.sleep').start()
        self.operator._kube = KubeFake()

    def use(self, fake):
        """Make the operator call the given fake KubeOperator."""
        self.operator._kube = fake
        return fake


class TestGetCrdObjects(KubeTestBase):
    """Tests for _get_crd_objects method."""

    def _get(self, exports, stored='v1'):
        self.use(KubeFake(exports=exports, stored_versions=stored))
        return self.operator._get_crd_objects(constants.KUBEVIRT_EXPORT_CRD)

    def test_empty_stdout_returns_empty(self):
        """Verify a CRD without objects returns []."""
        self.assertEqual(self._get(''), [])

    def test_none_stdout_returns_empty(self):
        """Verify an absent CRD returns []."""
        self.assertEqual(self._get('', stored=''), [])

    def test_objects_listed(self):
        """Verify every namespace/name is returned."""
        self.assertEqual(
            self._get('ns1/export1\n\nns2/export2\n'),
            ['ns1/export1', 'ns2/export2'],
        )

    def test_queries_given_crd_in_all_namespaces(self):
        """Verify the query targets the given CRD in all namespaces."""
        fake = self.use(KubeFake(stored_versions='v1'))
        self.operator._get_crd_objects(constants.KUBEVIRT_EXPORT_CRD)
        self.assertLess(-1, fake.index(
            'list_custom_resources', 'export.kubevirt.io', 'v1',
            'virtualmachineexports'))


class TestCrdHasStoredVersion(KubeTestBase):
    """Tests for _crd_has_stored_version method."""

    def _check(self, stored, version='v1'):
        self.use(KubeFake(stored_versions=stored))
        return self.operator._crd_has_stored_version(
            constants.KUBEVIRT_EXPORT_CRD, version)

    def test_empty_stdout_is_false(self):
        """Verify an absent CRD is not reported as newer."""
        self.assertFalse(self._check(''))

    def test_none_stdout_is_false(self):
        """Verify a failed read is not reported as newer."""
        self.use(KubeFake(stored_versions='v1',
                          fail=('get_custom_resource_definition',)))
        self.assertFalse(self.operator._crd_has_stored_version(
            constants.KUBEVIRT_EXPORT_CRD, 'v1'))

    def test_only_older_version_is_false(self):
        """Verify 'v1beta1' alone does not match 'v1'."""
        self.assertFalse(self._check('v1beta1'))

    def test_older_and_newer_is_true(self):
        """Verify both versions stored is reported as newer."""
        self.assertTrue(self._check('v1beta1 v1'))

    def test_only_newer_version_is_true(self):
        """Verify 'v1' alone is reported as newer."""
        self.assertTrue(self._check('v1'))

    def test_v1alpha1_does_not_match_v1beta1(self):
        """Verify the backup CRD of KubeVirt v1.8 is not reported."""
        self.assertFalse(self._check('v1alpha1', version='v1beta1'))


class TestNewerStorageCrds(LifecycleTestBase):
    """Tests for the CRDs whose storage version is newer."""

    def test_backup_crds_listed_with_v1beta1(self):
        """Verify the backup CRDs that break a rollback to v1.8 are listed.

        KubeVirt v1.10 stores them as v1beta1, v1.8 only knows v1alpha1
        and its CRD update is rejected while v1beta1 is stored.
        """
        crds = constants.KUBEVIRT_NEWER_STORAGE_CRDS
        self.assertEqual(crds[constants.KUBEVIRT_BACKUP_CRD], 'v1beta1')
        self.assertEqual(
            crds[constants.KUBEVIRT_BACKUP_TRACKER_CRD], 'v1beta1')
        self.assertEqual(crds[constants.KUBEVIRT_EXPORT_CRD], 'v1')


class TestRemoveNewerReleaseResources(KubeTestBase):
    """Tests for _remove_newer_release_resources method.

    Validates the cleanup of resources the older virt-operator
    cannot remove during a downgrade.
    """

    def _run(self, fake):
        self.use(fake)
        self.operator._remove_newer_release_resources('2.0', '1.0')

    def test_export_objects_block_downgrade(self):
        """Verify existing exports raise and nothing is deleted."""
        fake = KubeFake(exports='ns1/export1\n', stored_versions='v1')
        with self.assertRaises(RuntimeError) as ctx:
            self._run(fake)
        self.assertIn('Cannot downgrade', str(ctx.exception))
        self.assertIn('ns1/export1', str(ctx.exception))
        self.assertEqual(fake.deleted('crd'), [])
        self.assertEqual(fake.deleted('secret'), [])

    def test_crd_deleted_when_newer_version_stored(self):
        """Verify the export CRD is deleted when v1 is stored."""
        fake = KubeFake(stored_versions='v1beta1 v1')
        self._run(fake)
        self.assertEqual(
            fake.deleted('crd'), [constants.KUBEVIRT_EXPORT_CRD]
        )

    def test_crd_kept_when_newer_version_not_stored(self):
        """Verify the export CRD is kept when only v1beta1 is stored."""
        fake = KubeFake(stored_versions='v1beta1')
        self._run(fake)
        self.assertEqual(fake.deleted('crd'), [])

    def test_crd_kept_when_crd_absent(self):
        """Verify nothing is deleted for an absent export CRD."""
        fake = KubeFake(stored_versions='')
        self._run(fake)
        self.assertEqual(fake.deleted('crd'), [])

    def test_secrets_deleted_in_kubevirt_namespace(self):
        """Verify every newer-only secret is deleted in its namespace."""
        fake = KubeFake(stored_versions='v1beta1')
        self._run(fake)
        self.assertEqual(
            fake.deleted('secret'),
            constants.KUBEVIRT_NEWER_ONLY_SECRETS,
        )
        for call in fake.calls:
            if call[0] == 'kube_delete_secret':
                self.assertEqual(call[2], constants.HELM_NS_KUBEVIRT)

    def test_monitoring_client_certs_secret_is_deleted(self):
        """Verify the secret that blocked the older operator is listed."""
        self.assertIn(
            'kubevirt-virt-handler-monitoring-client-certs',
            constants.KUBEVIRT_NEWER_ONLY_SECRETS,
        )

    def test_crd_deleted_before_secrets(self):
        """Verify the CRD delete is issued before the secret deletes."""
        fake = KubeFake(stored_versions='v1')
        self._run(fake)
        self.assertLess(fake.index('delete_custom_resource_definition'),
                        fake.index('kube_delete_secret'))

    def test_waits_for_crd_to_be_gone(self):
        """Verify the CRD is read again after its delete, like --timeout."""
        fake = KubeFake(stored_versions='v1')
        self._run(fake)
        crd = constants.KUBEVIRT_EXPORT_CRD
        reads = [i for i, c in enumerate(fake.calls)
                 if c == ('get_custom_resource_definition', crd)]
        self.assertLess(
            fake.index('delete_custom_resource_definition', crd), reads[-1])

    def test_operator_stopped_before_crd_and_secrets(self):
        """Verify virt-operator is gone before anything is deleted.

        A running newer operator recreates the CRD and the secrets
        within seconds, which left the KubeVirt CR degraded on a real
        rollback.
        """
        fake = KubeFake(stored_versions='v1')
        self._run(fake)
        suspend = fake.index('patch_custom_resource', 'helmreleases')
        stop = fake.index('delete_custom_resource', 'deployments')
        wait = fake.index('kube_get_pods_by_selector')
        webhook = fake.index('kube_delete_validating_webhook_configuration')
        removals = [i for i, c in enumerate(fake.calls)
                    if c[0] in ('delete_custom_resource_definition',
                                'kube_delete_secret')]
        self.assertTrue(removals)
        self.assertLess(-1, suspend)
        self.assertLess(suspend, stop)
        self.assertLess(stop, wait)
        self.assertLess(wait, webhook)
        self.assertLess(webhook, min(removals))

    def test_operator_stopped_when_crd_already_old(self):
        """Verify the operator is stopped even if only secrets remain."""
        fake = KubeFake(stored_versions='v1beta1')
        self._run(fake)
        self.assertEqual(
            fake.deleted('deployments'),
            [constants.KUBEVIRT_OPERATOR_DEPLOYMENT],
        )

    def test_operator_kept_when_exports_block(self):
        """Verify a blocked downgrade leaves virt-operator running."""
        fake = KubeFake(exports='ns1/export1\n', stored_versions='v1')
        with self.assertRaises(RuntimeError):
            self._run(fake)
        self.assertEqual(fake.deleted('deployments'), [])

    def test_backup_objects_block_downgrade(self):
        """Verify existing VirtualMachineBackups raise before any change."""
        fake = KubeFake(
            objects={constants.KUBEVIRT_BACKUP_CRD: 'ns1/backup1\n'},
            stored={constants.KUBEVIRT_BACKUP_CRD: 'v1beta1'})
        with self.assertRaises(RuntimeError) as ctx:
            self._run(fake)
        self.assertIn(constants.KUBEVIRT_BACKUP_CRD, str(ctx.exception))
        self.assertIn('ns1/backup1', str(ctx.exception))
        self.assertEqual(fake.deleted('deployments'), [])
        self.assertEqual(fake.deleted('crd'), [])

    def test_every_crd_storing_newer_version_is_deleted(self):
        """Verify the state after an upgrade to KubeVirt v1.10.

        Same result whatever the target release is: v1.8 recreates the
        CRDs with its own versions, v1.7 does not know the backup CRDs.
        """
        backup = constants.KUBEVIRT_BACKUP_CRD
        tracker = constants.KUBEVIRT_BACKUP_TRACKER_CRD
        fake = KubeFake(stored_versions='v1beta1 v1', stored={
            backup: 'v1alpha1 v1beta1', tracker: 'v1alpha1 v1beta1'})
        self._run(fake)
        self.assertEqual(
            fake.deleted('crd'),
            [constants.KUBEVIRT_EXPORT_CRD, backup, tracker],
        )

    def test_backup_crds_kept_when_only_v1alpha1_stored(self):
        """Verify backup CRDs already at the v1.8 version are kept."""
        fake = KubeFake(stored={
            constants.KUBEVIRT_BACKUP_CRD: 'v1alpha1',
            constants.KUBEVIRT_BACKUP_TRACKER_CRD: 'v1alpha1'})
        self._run(fake)
        self.assertEqual(fake.deleted('crd'), [])

    def test_crds_deleted_after_operator_stop(self):
        """Verify no CRD is deleted while the newer operator may run."""
        fake = KubeFake(stored={
            constants.KUBEVIRT_BACKUP_CRD: 'v1beta1'})
        self._run(fake)
        self.assertLess(fake.index('kube_get_pods_by_selector'),
                        fake.index('delete_custom_resource_definition'))


class TestStopNewerOperator(KubeTestBase):
    """Tests for _stop_newer_operator method."""

    def _run(self, fake):
        self.use(fake)
        self.operator._stop_newer_operator()
        return fake

    def _call(self, *words):
        fake = self._run(KubeFake())
        return fake.calls[fake.index(*words)]

    def test_helmrelease_suspended_first(self):
        """Verify the kubevirt-app HelmRelease is suspended first.

        FluxCD drift correction recreated the deleted newer operator
        three seconds later when only the framework had suspended it.
        """
        fake = self._run(KubeFake())
        suspend = fake.calls[0]
        self.assertEqual(suspend[0], 'patch_custom_resource')
        self.assertEqual(suspend[3], constants.HELM_RELEASE_NS)
        self.assertEqual(suspend[4], 'helmreleases')
        self.assertEqual(suspend[5], constants.HELM_APP_KUBEVIRT)
        self.assertEqual(suspend[6], {'spec': {'suspend': True}})

    def test_unconfirmed_suspend_raises_before_delete(self):
        """Verify nothing is deleted if the suspend is not confirmed."""
        fake = KubeFake(hr_suspend=False)
        with self.assertRaises(RuntimeError) as ctx:
            self._run(fake)
        self.assertIn('suspend', str(ctx.exception))
        self.assertEqual(fake.deleted('deployments'), [])
        self.assertEqual(
            fake.deleted('validatingwebhookconfiguration'), []
        )

    def test_missing_helmrelease_raises(self):
        """Verify a failed suspend read is treated as not suspended."""
        with self.assertRaises(RuntimeError):
            self._run(KubeFake(fail=('get_custom_resource',)))

    def test_deployment_deleted_and_waited(self):
        """Verify the operator Deployment is deleted in its namespace."""
        delete = self._call('delete_custom_resource', 'deployments')
        self.assertEqual(delete[1:], (
            'apps', 'v1', constants.HELM_NS_KUBEVIRT, 'deployments',
            constants.KUBEVIRT_OPERATOR_DEPLOYMENT))

    def test_waits_for_operator_pods_to_terminate(self):
        """Verify it waits for the operator pods, not only the Deployment."""
        wait = self._call('kube_get_pods_by_selector')
        self.assertEqual(wait[1:], (
            constants.HELM_NS_KUBEVIRT,
            constants.KUBEVIRT_OPERATOR_POD_SELECTOR, ''))

    def test_wait_polls_until_pods_are_gone(self):
        """Verify the pods are read again while they still exist."""
        fake = self._run(KubeFake(pods=[['pod'], ['pod'], []]))
        self.assertEqual(
            [c[0] for c in fake.calls].count('kube_get_pods_by_selector'), 3)

    def test_wait_gives_up_after_timeout(self):
        """Verify a pod that never goes away does not hang the hook."""
        fake = KubeFake(pods=[['pod']] * 10)
        with patch('k8sapp_kubevirt.lifecycle.lifecycle_kubevirt.time.time',
                   side_effect=range(0, 100000, 1000)):
            self._run(fake)
        self.assertEqual(fake.deleted('validatingwebhookconfiguration'),
                         [constants.KUBEVIRT_OPERATOR_WEBHOOK])

    def test_operator_webhook_deleted_after_pods_are_gone(self):
        """Verify the Fail-policy webhook is removed after the operator.

        With no operator pod behind it, the webhook rejected the KubeVirt
        CR patch of the target chart and the app went apply-failed.
        """
        fake = self._run(KubeFake())
        self.assertEqual(fake.deleted('validatingwebhookconfiguration'),
                         [constants.KUBEVIRT_OPERATOR_WEBHOOK])
        self.assertLess(
            fake.index('kube_get_pods_by_selector'),
            fake.index('kube_delete_validating_webhook_configuration'),
        )

    def test_kubectl_errors_after_suspend_do_not_raise(self):
        """Verify an absent operator or webhook does not stop the downgrade."""
        fake = self._run(KubeFake(fail=(
            'delete_custom_resource', 'kube_get_pods_by_selector',
            'kube_delete_validating_webhook_configuration')))
        self.assertEqual(len(fake.calls), 6)

    def test_exportproxy_pdb_deleted_after_operator(self):
        """Verify the orphan exportproxy PDB is removed once it is safe.

        The older operator deletes virt-exportproxy but never its PDB.
        It is deleted after the newer operator is gone, which would
        otherwise recreate it.
        """
        fake = self._run(KubeFake())
        pdb = fake.calls[fake.index('delete_custom_resource',
                                    'poddisruptionbudgets')]
        self.assertEqual(pdb[1:], (
            'policy', 'v1', constants.HELM_NS_KUBEVIRT,
            'poddisruptionbudgets', constants.KUBEVIRT_EXPORTPROXY_PDB))
        self.assertLess(fake.index('kube_get_pods_by_selector'),
                        fake.index('delete_custom_resource',
                                   'poddisruptionbudgets'))


class TestPreDowngradeNewerResources(KubeTestBase):
    """Tests for the pre_downgrade call into the cleanup."""

    def _hook_info(self):
        hook_info = MagicMock()
        hook_info.extra = {
            LifecycleConstants.FROM_APP_VERSION: '2.0',
            LifecycleConstants.TO_APP_VERSION: '1.0',
        }
        return hook_info

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_remove_newer_release_resources',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=[],
    )
    def test_cleanup_called_with_versions(self, _vmis, mock_remove):
        """Verify pre_downgrade runs the cleanup with both versions."""
        self.operator.pre_downgrade(self._hook_info())
        mock_remove.assert_called_once_with('2.0', '1.0')

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_remove_newer_release_resources',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=['default/test-vm'],
    )
    def test_cleanup_skipped_with_active_vmis(self, _vmis, mock_remove):
        """Verify nothing is removed while VMIs are active."""
        with self.assertRaises(RuntimeError):
            self.operator.pre_downgrade(self._hook_info())
        mock_remove.assert_not_called()

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_transfer_cdi_ownership',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_remove_newer_release_resources',
        side_effect=RuntimeError('exports exist'),
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=[],
    )
    def test_cleanup_failure_stops_downgrade(
        self, _vmis, _mock_remove, mock_transfer
    ):
        """Verify a cleanup error aborts before CDI is touched."""
        with self.assertRaises(RuntimeError):
            self.operator.pre_downgrade(self._hook_info())
        mock_transfer.assert_not_called()

    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_remove_standalone_cdi_release',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_transfer_cdi_ownership',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_remove_newer_release_resources',
    )
    @patch.object(
        KubeVirtAppLifecycleOperator,
        '_get_active_vmis',
        return_value=[],
    )
    def test_cdi_release_removed_after_ownership_transfer(
        self, _vmis, _mock_remove, mock_transfer, mock_cdi
    ):
        """Verify CDI is handed to kubevirt-app before its release goes."""
        manager = MagicMock()
        manager.attach_mock(mock_transfer, 'transfer')
        manager.attach_mock(mock_cdi, 'remove_cdi')
        self.operator.pre_downgrade(self._hook_info())
        mock_cdi.assert_called_once_with()
        self.assertEqual(
            [c[0] for c in manager.mock_calls], ['transfer', 'remove_cdi']
        )


class TestRemoveStandaloneCdiRelease(KubeTestBase):
    """Tests for _remove_standalone_cdi_release method."""

    def _run(self, fake=None):
        fake = self.use(fake or KubeFake(secrets={
            'sh.helm.release.v1.cdi.v1': constants.HELM_APP_CDI,
            'sh.helm.release.v1.kubevirt-app.v1':
                constants.HELM_APP_KUBEVIRT}))
        self.operator._remove_standalone_cdi_release()
        return fake

    def test_existing_cdi_steps_kept_in_order(self):
        """Verify the CDI handover steps still run in the same order."""
        fake = self._run()
        steps = [
            fake.index('patch_custom_resource', 'helmreleases'),
            fake.index('delete_custom_resource', 'cdi-operator'),
            fake.index('delete_custom_resource', 'cdi-apiserver'),
            fake.index('apply_clusterwide_custom_resource', 'cdis'),
            fake.index('delete_custom_resource', 'helmreleases'),
        ]
        self.assertNotIn(-1, steps)
        self.assertEqual(steps, sorted(steps))
        # cdi-operator is waited on before the other deployments go
        self.assertLess(fake.index('get_custom_resource', 'cdi-operator'),
                        fake.index('delete_custom_resource', 'cdi-apiserver'))

    def test_cdi_deployments_deleted(self):
        """Verify every CDI Deployment is deleted in the cdi namespace."""
        fake = self._run()
        self.assertEqual(fake.deleted('deployments'), [
            'cdi-operator', 'cdi-apiserver', 'cdi-deployment',
            'cdi-uploadproxy'])
        for call in fake.calls:
            if call[0] == 'delete_custom_resource' and 'deployments' in call:
                self.assertEqual(call[3], constants.HELM_NS_CDI)

    def test_cdi_status_cleared(self):
        """Verify the CDI CR status versions are emptied."""
        fake = self._run()
        status = fake.calls[fake.index('apply_clusterwide_custom_resource')]
        self.assertEqual(status[1:], (
            'cdi.kubevirt.io', 'v1beta1', 'cdis', 'cdi',
            {'status': {'observedVersion': '', 'operatorVersion': ''}}))

    def test_cdi_helmchart_deleted(self):
        """Verify the HelmChart created for the cdi HelmRelease is removed."""
        fake = self._run()
        chart = fake.calls[fake.index('delete_custom_resource', 'helmcharts')]
        self.assertEqual(
            chart[-1], f'{constants.HELM_RELEASE_NS}-{constants.HELM_APP_CDI}')
        self.assertEqual(chart[3], constants.HELM_RELEASE_NS)

    def test_cdi_release_secrets_deleted_by_label_not_uninstall(self):
        """Verify only the cdi Helm release records are deleted.

        helm uninstall would also delete the CDI resources now owned by
        kubevirt-app, so the release secrets are deleted directly and the
        kubevirt-app release records are kept.
        """
        fake = self._run()
        self.assertEqual(fake.deleted('secret'),
                         ['sh.helm.release.v1.cdi.v1'])
        self.assertLess(-1, fake.index('kube_list_secret',
                                       constants.HELM_RELEASE_NS))

    def test_release_records_removed_after_helmrelease(self):
        """Verify the records go after the HelmRelease that owns them."""
        fake = self._run()
        helmrelease = fake.index('delete_custom_resource', 'helmreleases')
        self.assertLess(helmrelease,
                        fake.index('delete_custom_resource', 'helmcharts'))
        self.assertLess(helmrelease, fake.index('kube_delete_secret'))

    def test_kubectl_errors_do_not_raise(self):
        """Verify absent cdi objects do not stop the downgrade."""
        fake = self._run(KubeFake(fail=(
            'patch_custom_resource', 'delete_custom_resource',
            'apply_clusterwide_custom_resource', 'kube_list_secret')))
        self.assertLess(-1, fake.index('kube_list_secret'))
