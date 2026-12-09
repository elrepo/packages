# Define the kmod package name here.
%define kmod_name	qla2xxx

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 5.14.0-741.20.1.el9_9}

%{!?dist: %define dist .el9}

Name:		kmod-%{kmod_name}
Version:	10.02.10.100
Release:	8%{?dist}
Summary:	%{kmod_name} kernel module(s)
Group:		System Environment/Kernel
License:	GPLv2
URL:		http://www.kernel.org/

# Sources.
Source0:	%{kmod_name}-%{version}.tar.gz
Source5:	GPL-v2.0.txt

# Source code patches
Patch0:		elrepo-%{kmod_name}-rhel_differences.el9_7.patch

%define __spec_install_post \
		/usr/lib/rpm/check-buildroot \
		/usr/lib/rpm/redhat/brp-ldconfig \
		/usr/lib/rpm/brp-compress \
		/usr/lib/rpm/brp-strip-comment-note /usr/bin/strip /usr/bin/objdump \
		/usr/lib/rpm/brp-strip-static-archive /usr/bin/strip \
		/usr/lib/rpm/redhat/brp-python-bytecompile "" "1" "0" \
		/usr/lib/rpm/brp-python-hardlink \
		/usr/lib/rpm/redhat/brp-mangle-shebangs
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

BuildRoot:			%(mktemp -ud %{_tmppath}/%{name}-%{version}-%{release}-XXXXXX)

ExclusiveArch:		x86_64

BuildRequires:		elfutils-libelf-devel
BuildRequires:		kernel-abi-stablelists
BuildRequires:		kernel-devel = %{kmod_kernel_version}
BuildRequires:		kernel-rpm-macros
BuildRequires:		redhat-rpm-config
BuildRequires:		rpm-build
BuildRequires:		gcc
BuildRequires:		make

Provides:			kernel-modules >= %{kmod_kernel_version}.%{_arch}
Provides:			kmod-%{kmod_name} = %{?epoch:%{epoch}:}%{version}-%{release}

Requires:			kernel >= %{kmod_kernel_version}
Requires:			kernel-core-uname-r >= %{kmod_kernel_version}

Requires(post):		%{_sbindir}/depmod
Requires(postun):	%{_sbindir}/depmod
Requires(post):		%{_sbindir}/weak-modules
Requires(postun):	%{_sbindir}/weak-modules

%description
This package provides the %{kmod_name} kernel module(s).
It is built to depend upon the specific ABI provided by a range of releases
of the same variant of the Linux kernel and not on any one specific build.

%prep
%setup -q -n %{kmod_name}-%{version}
echo "override %{kmod_name} * weak-updates/%{kmod_name}" > kmod-%{kmod_name}.conf

# Apply patch(es)
%patch0 -p1

%build
%{__make} -C %{kernel_source} %{?_smp_mflags} V=1 modules M=$PWD \
	CONFIG_SCSI_QLA_FC=m \
	EXTRA_CFLAGS='-DCONFIG_SCSI_QLA_FC'

whitelist="/lib/modules/kabi-current/kabi_stablelist_%{_target_cpu}"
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
                if [ -e "/$k_dir/symvers.gz" ]; then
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
* Tue Dec 08 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-8
- Source code updated from RHEL 9.9 errata kernel-5.14.0-741.31.1.el9_9
  - scsi: qla2xxx: Derive physical port from real INTx pin on Hyper-V DDA guests (Laurence Oberman) [RHEL-307269]
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Tue Dec 01 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-7
- Source code updated from RHEL 9.9 errata kernel-5.14.0-741.29.1.el9_9
  - scsi: qla2xxx: Zero-init bsg stack buffers to avoid info leak (Ewan D. Milne) [RHEL-304586] {CVE-2026-89843}
  - scsi: qla2xxx: Drop vport reference under lock in report ID acquisition (Ewan D. Milne) [RHEL-293944]
  - scsi: qla2xxx: Hold vport reference in qla24xx_report_id_acquisition() (Ewan D. Milne) [RHEL-293944] {CVE-2026-89861}
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Fri Nov 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-6
- Source code updated from RHEL 9.9 errata kernel-5.14.0-741.24.1.el9_9
  - scsi: qla2xxx: Unlink NVMe unsol ctx before freeing on LS reject error (CKI Backport Bot) [RHEL-298329] {CVE-2026-97528}
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Thu Nov 12 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-5
- Source code unchanged in RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Thu Sep 24 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-4
- Source code updated from RHEL 9.8 errata kernel-5.14.0-687.51.1.el9_8
  - scsi: qla2xxx: Bound rsp_info_len to avoid OOB sense-data read (CKI Backport Bot) [RHEL-262595] {CVE-2026-89846}
- Built against RHEL 9.8 GA kernel-5.14.0-687.5.3.el9_8

* Wed Sep 16 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-3
- Source code updated from RHEL 9.8 errata kernel-5.14.0-687.48.1.el9_8
  - scsi: qla2xxx: Clear cmds after chip reset (CKI Backport Bot) [RHEL-235907] {CVE-2025-68745}
  - scsi: qla2xxx: Add support to report MPI FW state (Ewan D. Milne) [RHEL-181886]
- Built against RHEL 9.8 GA kernel-5.14.0-687.5.3.el9_8

* Tue Jun 23 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-2
- Source code updated from RHEL 9.8 errata kernel-5.14.0-687.17.1.el9_8
  - scsi: qla2xxx: Completely fix fcport double free (Ewan D. Milne) [RHEL-179754] {CVE-2026-43414}
- Built against RHEL 9.8 GA kernel-5.14.0-687.5.3.el9_8

* Wed May 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.10.100-1
- Source code updated from RHEL 9.8 errata kernel-5.14.0-687.10.1.el9_8
  - scsi: qla2xxx: Fix improper freeing of purex item (CKI Backport Bot) [RHEL-159223] {CVE-2025-68741}
- Built against RHEL 9.8 GA kernel-5.14.0-687.5.3.el9_8

* Tue Apr 21 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.400-4
- Source code updated from RHEL 9.7 kernel-5.14.0-611.49.1.el9_7
  - scsi: qla2xxx: Fix improper freeing of purex item (CKI Backport Bot) [RHEL-159222] {CVE-2025-68741}
  - scsi: qla2xxx: Allow recovery for tape devices (Ewan D. Milne) [RHEL-153437]

* Thu Mar 19 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.400-3
- Source code updated from RHEL 9.7 kernel-5.14.0-611.36.1.el9_7
  - scsi: qla2xxx: Fix bsg_done() causing double free (Ewan D. Milne) [RHEL-146049]

* Fri Jan 02 2026 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.400-2
- Fix problems in posttrans section
- Fix macro usage in files section

* Mon Nov 17 2025 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.400-1
- Rebuilt against RHEL 9.7 GA kernel
- Source code updated from 9.7 GA kernel
- Fix hard-coded arch in post section
- Update rhel_differences patch for 9.7

* Wed May 14 2025 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.300-1
- Rebuilt against RHEL 9.6 GA kernel
- Source code from kernel-5.14.0-570.12.1.el9_6

* Tue Nov 12 2024 Philip J Perry <phil@elrepo.org> - 10.02.09.200-1
- Rebuilt for RHEL 9.5
- Source updated from RHEL 9.5 GA kernel
- Remove patches added in last release as these are now included in the SRC

* Wed Aug 28 2024 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-2
- Add upstream patches missing from EL9 but are in EL8

* Wed Aug 28 2024 Tuan Hoang <tqhoang@elrepo.org> - 10.02.09.100-1
- Correct the version number
- Source code updated from RHEL 9.4 kernel-5.14.0-427.33.1.el9_4
- Fixes CVE-2024-36025
  [https://access.redhat.com/errata/RHSA-2024:5928]

* Wed May 01 2024 Akemi Yagi <toracat@elrepo.org> - 10.02.08.200-4
- Rebuilt for RHEL 9.4
- Source updated from RHEL 9.4 kernel

* Fri Jan 26 2024 Tuan Hoang <tqhoang@elrepo.org> - 10.02.08.200-3
- Rebuilt against RHEL 9.3 errata kernel 5.14.0-362.18.1.el9_3

* Sat Dec 16 2023 Tuan Hoang <tqhoang@elrepo.org> - 10.02.08.200-2
- Rebuilt against RHEL 9.3 errata kernel 5.14.0-362.13.1.el9_3

* Tue Nov 07 2023 Philip J Perry <phil@elrepo.org> - 10.02.08.200-1
- Rebuilt for RHEL 9.3
- Source updated from RHEL 9.3 kernel

* Tue May 09 2023 Philip J Perry <phil@elrepo.org> - 10.02.07.900-1
- Rebuilt for RHEL 9.2 
- Source updated from RHEL 9.2 kernel

* Wed Mar 29 2023 Philip J Perry <phil@elrepo.org> - 10.02.07.400-2
- Rebuilt against kernel 5.14.0-162.22.2.el9_1

* Tue Nov 15 2022 Philip J Perry <phil@elrepo.org> - 10.02.07.400-1
- Rebuilt for RHEL 9.1
- Source updated from RHEL 9.1 kernel

* Tue May 17 2022 Philip J Perry <phil@elrepo.org> - 10.02.00.106-1
- Initial build for RHEL 9
- Backported from kernel-5.14.0-70.13.1.el9_0
