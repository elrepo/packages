# Define the kmod package name here.
%define kmod_name		qla2xxx

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 4.18.0-553.el8_10}

%{!?dist: %define dist .el8}

Name:		kmod-%{kmod_name}
Version:	10.02.09.100
Release:	9%{?dist}
Summary:	%{kmod_name} kernel module(s)
Group:		System Environment/Kernel
License:	GPLv2
URL:		http://www.kernel.org/

# Sources
Source0:	%{kmod_name}-%{version}.tar.gz
Source5:	GPL-v2.0.txt

# Source code patches
Patch0: 	elrepo-qla2xxx-revert-removed-devices.el8.10.patch
Patch1: 	0001-scsi-qla2xxx-Completely-fix-fcport-double-free.patch

# Fix for the SB-signing issue caused by a bug in /usr/lib/rpm/brp-strip
# https://bugzilla.redhat.com/show_bug.cgi?id=1967291

%define __spec_install_post	/usr/lib/rpm/check-buildroot \
				/usr/lib/rpm/redhat/brp-ldconfig \
				/usr/lib/rpm/brp-compress \
				/usr/lib/rpm/brp-strip-comment-note /usr/bin/strip /usr/bin/objdump \
				/usr/lib/rpm/brp-strip-static-archive /usr/bin/strip \
				/usr/lib/rpm/brp-python-bytecompile "" 1 \
				/usr/lib/rpm/brp-python-hardlink \
				PYTHON3="/usr/libexec/platform-python" /usr/lib/rpm/redhat/brp-mangle-shebangs
%define findpat %( echo "%""P" )
%define __find_requires /usr/lib/rpm/redhat/find-requires.ksyms
%define __find_provides /usr/lib/rpm/redhat/find-provides.ksyms %{kmod_name} %{?epoch:%{epoch}:}%{version}-%{release}
%define dup_state_dir %{_localstatedir}/lib/rpm-state/kmod-dups
%define kver_state_dir %{dup_state_dir}/kver
%define kver_state_file %{kver_state_dir}/%{kmod_kernel_version}.%{_arch}
%define dup_module_list %{dup_state_dir}/rpm-kmod-%{kmod_name}-modules
%define debug_package %{nil}

%global _use_internal_dependency_generator 0
%global kernel_source() %{_usrsrc}/kernels/%{kmod_kernel_version}.%{_arch}

BuildRoot:	%(mktemp -ud %{_tmppath}/%{name}-%{version}-%{release}-XXXXXX)

ExclusiveArch:	x86_64

BuildRequires:	elfutils-libelf-devel
BuildRequires:	kernel-devel = %{kmod_kernel_version}
BuildRequires:	kernel-abi-whitelists
BuildRequires:	kernel-rpm-macros
BuildRequires:	redhat-rpm-config

Provides:	kernel-modules >= %{kmod_kernel_version}.%{_arch}
Provides:	kmod-%{kmod_name} = %{?epoch:%{epoch}:}%{version}-%{release}

Requires(post):	%{_sbindir}/weak-modules
Requires(postun):	%{_sbindir}/weak-modules
Requires:	kernel >= %{kmod_kernel_version}

%description
This package provides the %{kmod_name} kernel module(s).
It is built to depend upon the specific ABI provided by a range of releases
of the same variant of the Linux kernel and not on any one specific build.

%prep
%setup -q -n %{kmod_name}-%{version}
echo "override %{kmod_name} * weak-updates/%{kmod_name}" > kmod-%{kmod_name}.conf

# Apply patch(es)
%patch0 -p1
%patch1 -p4

%build
%{__make} -C %{kernel_source} %{?_smp_mflags} modules M=$PWD \
	CONFIG_SCSI_QLA_FC=m \
	EXTRA_CFLAGS='-DCONFIG_SCSI_QLA_FC'

whitelist="/lib/modules/kabi-current/kabi_whitelist_%{_target_cpu}"
for modules in $( find . -name "*.ko" -type f -printf "%{findpat}\n" | sed 's|\.ko$||' | sort -u ) ; do
	# update greylist
	nm -u ./$modules.ko | sed 's/.*U //' |  sed 's/^\.//' | sort -u | while read -r symbol; do
		grep -q "^\s*$symbol\$" $whitelist || echo "$symbol" >> ./greylist
	done
done
sort -u greylist | uniq > greylist.txt

%install
%{__install} -d %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_name}/
%{__install} %{kmod_name}.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_name}/
%{__install} -d %{buildroot}%{_sysconfdir}/depmod.d/
%{__install} -m 0644 kmod-%{kmod_name}.conf %{buildroot}%{_sysconfdir}/depmod.d/
%{__install} -d %{buildroot}%{_defaultdocdir}/kmod-%{kmod_name}-%{version}/
%{__install} -m 0644 %{SOURCE5} %{buildroot}%{_defaultdocdir}/kmod-%{kmod_name}-%{version}/
%{__install} -m 0644 greylist.txt %{buildroot}%{_defaultdocdir}/kmod-%{kmod_name}-%{version}/

# strip the modules(s)
find %{buildroot} -name \*.ko -type f | xargs --no-run-if-empty %{__strip} --strip-debug

# Sign the modules(s)
%if %{?_with_modsign:1}%{!?_with_modsign:0}
# If the module signing keys are not defined, define them here.
%{!?privkey: %define privkey %{_sysconfdir}/pki/SECURE-BOOT-KEY.priv}
%{!?pubkey: %define pubkey %{_sysconfdir}/pki/SECURE-BOOT-KEY.der}
for module in $(find %{buildroot} -type f -name \*.ko);
do %{_usrsrc}/kernels/%{kmod_kernel_version}.%{_arch}/scripts/sign-file \
sha256 %{privkey} %{pubkey} $module;
done
%endif

%clean
%{__rm} -rf %{buildroot}

%post
modules=( $(find /lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_name} | grep '\.ko$') )
printf '%s\n' "${modules[@]}" | %{_sbindir}/weak-modules --add-modules --no-initramfs

mkdir -p "%{kver_state_dir}"
touch "%{kver_state_file}"

exit 0

%posttrans
# We have to re-implement part of weak-modules here because it doesn't allow
# calling initramfs regeneration separately
if [ -f "%{kver_state_file}" ]; then
	kver_base="%{kmod_kernel_version}"
	kvers=$(ls -d "/lib/modules/${kver_base%%%%-*}"*)

	for k_dir in $kvers; do
		k="${k_dir#/lib/modules/}"

		tmp_initramfs="/boot/initramfs-$k.tmp"
		dst_initramfs="/boot/initramfs-$k.img"

		# The same check as in weak-modules: we assume that the kernel present
		# if the symvers file exists.
		if [ -e "$k_dir/symvers.gz" ]; then
			/usr/bin/dracut -f "$tmp_initramfs" "$k" || exit 1
			cmp -s "$tmp_initramfs" "$dst_initramfs"
			if [ "$?" = 1 ]; then
				mv "$tmp_initramfs" "$dst_initramfs"
			else
				rm -f "$tmp_initramfs"
			fi
		fi
	done

	rm -f "%{kver_state_file}"
	rmdir "%{kver_state_dir}" 2> /dev/null
fi

rmdir "%{dup_state_dir}" 2> /dev/null

exit 0

%preun
if rpm -q --filetriggers kmod 2> /dev/null| grep -q "Trigger for weak-modules call on kmod removal"; then
	mkdir -p "%{kver_state_dir}"
	touch "%{kver_state_file}"
fi

mkdir -p "%{dup_state_dir}"
rpm -ql kmod-%{kmod_name}-%{version}-%{release}.%{_arch} | grep '\.ko$' > "%{dup_module_list}"

%postun
if rpm -q --filetriggers kmod 2> /dev/null| grep -q "Trigger for weak-modules call on kmod removal"; then
	initramfs_opt="--no-initramfs"
else
	initramfs_opt=""
fi

modules=( $(cat "%{dup_module_list}") )
rm -f "%{dup_module_list}"
printf '%s\n' "${modules[@]}" | %{_sbindir}/weak-modules --remove-modules $initramfs_opt

rmdir "%{dup_state_dir}" 2> /dev/null

exit 0

%files
%defattr(644,root,root,755)
/lib/modules/%{kmod_kernel_version}.%{_arch}/
%config %{_sysconfdir}/depmod.d/kmod-%{kmod_name}.conf
%doc %{_defaultdocdir}/kmod-%{kmod_name}-%{version}/

%changelog
* Tue Dec 01 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-9
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.191.1.el8_10.x86_64
- scsi: qla2xxx: Zero-init bsg stack buffers to avoid info leak (Ewan D. Milne) [RHEL-304593] {CVE-2026-89843}
- scsi: qla2xxx: Drop vport reference under lock in report ID acquisition (Ewan D. Milne) [RHEL-293941]
- scsi: qla2xxx: Hold vport reference in qla24xx_report_id_acquisition() (Ewan D. Milne) [RHEL-293941] {CVE-2026-89861}
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10.x86_64

* Fri Nov 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-8
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.187.1.el8_10.x86_64
- scsi: qla2xxx: Unlink NVMe unsol ctx before freeing on LS reject error (CKI Backport Bot) [RHEL-298315] {CVE-2026-97528}
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10.x86_64

* Thu Sep 24 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-7
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.168.1.el8_10.x86_64
- scsi: qla2xxx: Bound rsp_info_len to avoid OOB sense-data read (CKI Backport Bot) [RHEL-262571] {CVE-2026-89846}
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10.x86_64

* Wed Sep 16 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-6
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.163.1.el8_10.x86_64
- scsi: qla2xxx: Clear cmds after chip reset (CKI Backport Bot) [RHEL-230822] {CVE-2025-68745}
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10.x86_64

* Tue Jun 23 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-5
- Add patch to preemptively fix CVE-2026-43414

* Tue Apr 21 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-4
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.120.1.el8_10.x86_64
- scsi: qla2xxx: Fix improper freeing of purex item (CKI Backport Bot) [RHEL-159219] {CVE-2025-68741}

* Wed Apr 15 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-3
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.117.1.el8_10.x86_64
- scsi: qla2xxx: Fix bsg_done() causing double free (Ewan D. Milne) [RHEL-153405] {CVE-2025-71238}
- Fix hard-coded arch in post section
- Fix problems in posttrans section
- Fix macro usage in files section

* Wed Aug 28 2024 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-2
- Source code updated from RHEL 8.10 errata kernel-4.18.0-553.16.1.el8_10.x86_64
- scsi: qla2xxx: Fix double free of fcport (Ewan D. Milne) [RHEL-39549] {CVE-2024-26929}
- scsi: qla2xxx: Fix double free of the ha->vp_map pointer (Ewan D. Milne) [RHEL-39549] {CVE-2024-26930}
- scsi: qla2xxx: Fix command flush on cable pull (Ewan D. Milne) [RHEL-39549] {CVE-2024-26931}
- scsi: qla2xxx: Fix off by one in qla_edif_app_getstats() (Ewan D. Milne) [RHEL-39717] {CVE-2024-36025}
 
* Wed May 22 2024 Akemi Yagi <toracat@elrepo.org> - 10.02.09.100-1
- Rebuilt for RHEL 8.10
- Source code updated from RHEL kernel-4.18.0-553.el8_10

* Tue Nov 14 2023 Philip J Perry <phil@elrepo.org> 10.02.08.200-1
- Rebuilt for RHEL 8.9
- Source code updated from RHEL kernel-4.18.0-513.5.1.el8_9.x86_64

* Wed Jul 12 2023 Philip J Perry <phil@elrepo.org> 10.02.07.900-1
- Rebuilt for RHEL 8.8
- Source code updated from RHEL kernel-4.18.0-477.10.1.el8_8
  [https://elrepo.org/bugs/view.php?id=1363]

* Sun Jan 15 2023 Philip J Perry <phil@elrepo.org> 10.02.07.400-2
- Rebuilt against kernel-4.18.0-425.10.1.el8_7 due to a bug in the RHEL kernel
  [https://access.redhat.com/solutions/6985596]

* Tue Nov 08 2022 Philip J Perry <phil@elrepo.org> 10.02.07.400-1
- Rebuilt for RHEL 8.7
- Source code updated from RHEL kernel-4.18.0-425.3.1.el8

* Tue May 10 2022 Philip J Perry <phil@elrepo.org> 10.02.06.200-1
- Rebuilt for RHEL 8.6
- Source code updated from RHEL kernel-4.18.0-372.9.1.el8.x86_64

* Sat Nov 13 2021 Philip J Perry <phil@elrepo.org> 10.02.00.106-1
- Rebuilt for RHEL8.5
- Source code updated from RHEL kernel-4.18.0-348.el8.x86_64
- Fix SB-signing issue caused by /usr/lib/rpm/brp-strip
  [https://bugzilla.redhat.com/show_bug.cgi?id=1967291]
- Update stripping of modules

* Tue May 18 2021 Philip J Perry <phil@elrepo.org> 10.02.00.104-1
- Rebuilt for RHEL8.4
- Source code updated from RHEL kernel-4.18.0-305.el8.x86_64

* Sat Dec 19 2020 Philip J Perry <phil@elrepo.org> 10.01.00.25.08.3-2
- Use patch to revert removed devices
- Fix updating of initramfs image
  [https://elrepo.org/bugs/view.php?id=1060]

* Wed Nov 04 2020 Philip J Perry <phil@elrepo.org> 10.01.00.25.08.3-1
- Rebuilt for RHEL8.3
- Source code updated from RHEL kernel-4.18.0-240.el8.x86_64
- Revert removal of PCI_DEVICE_IDs for older devices
  [https://github.com/elrepo/packages/commit/1ef89751cfe949dc5a8947c7e4c42d6dc5c3a7a1]

* Wed Jun 17 2020 Philip J Perry <phil@elrepo.org> 10.01.00.21.08.2-1
- Initial el8 build of the kmod package.
  [https://elrepo.org/bugs/view.php?id=1010]
- Backported from RHEL-8.2 kernel-4.18.0-193.el8
- Revert removal of PCI_DEVICE_IDs for older devices
  [https://github.com/elrepo/packages/commit/1ef89751cfe949dc5a8947c7e4c42d6dc5c3a7a1]
