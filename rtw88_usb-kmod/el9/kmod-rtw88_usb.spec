# Define the kmod package name here.
%define kmod_name	rtw88_usb

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 5.14.0-741.20.1.el9_9}

%{!?dist: %define dist .el9}

Name:		kmod-%{kmod_name}
Version:	0.0
Release:	18%{?dist}
Summary:	%{kmod_name} kernel module(s)
Group:		System Environment/Kernel
License:	GPLv2
URL:		http://www.kernel.org/

# Sources
Source0:	%{kmod_name}-%{version}.tar.gz
Source5:	GPL-v2.0.txt

# Source code patches
Patch0: 	0000-wifi-rtw88-add-WQ_PERCPU-to-alloc_workqueue-users.patch

# Fix for the SB-signing issue caused by a bug in /usr/lib/rpm/brp-strip
# https://bugzilla.redhat.com/show_bug.cgi?id=1967291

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

# List of rtw88 modules
# Keep in sync with make command args below
%define rtw88_modules "rtw88_usb rtw88_8723du rtw88_88xxa rtw88_8812a rtw88_8812au rtw88_8814a rtw88_8814ae rtw88_8814au rtw88_8821a rtw88_8821au rtw88_8821cu rtw88_8822cu"

cat /dev/null > kmod-%{kmod_name}.conf
for modules in `echo -n %{rtw88_modules}`
do
	echo "override $modules * weak-updates/%{kmod_name}" >> kmod-%{kmod_name}.conf
done

# Apply patch(es)
%patch0 -p6 -R

%build
%{__make} -C %{kernel_source} %{?_smp_mflags} V=1 modules M=$PWD \
	CONFIG_RTW88_USB=m \
	CONFIG_RTW88_8723D=m \
	CONFIG_RTW88_8723DU=m \
	CONFIG_RTW88_88XXA=m \
	CONFIG_RTW88_8812A=m \
	CONFIG_RTW88_8812AU=m \
	CONFIG_RTW88_8814A=m \
	CONFIG_RTW88_8814AE=m \
	CONFIG_RTW88_8814AU=m \
	CONFIG_RTW88_8821A=m \
	CONFIG_RTW88_8821AU=m \
	CONFIG_RTW88_8821C=m \
	CONFIG_RTW88_8821CU=m \
	CONFIG_RTW88_8822C=m \
	CONFIG_RTW88_8822CU=m \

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
for modules in `echo -n %{rtw88_modules}`
do
	find . -name ${modules}.ko -exec \
	%{__install} -t %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_name}/ \
	{} +
done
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
* Wed Dec 30 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-18
- Add support for RTW88_8814AE
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Fri Dec 25 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-17
- Add patch to revert invalid alloc_workqueue flag for all rtw88 usb devices
  [https://elrepo.org/bugs/view.php?id=1627]
- Add rtw88_usb to list of modules
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Fri Dec 18 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-16
- Source code updated from RHEL 9.9 errata kernel-5.14.0-741.36.1.el9_9
  - wifi: rtw88: sdio: zero the padding added to a TX transfer (Jose Ignacio Tornos Martinez) [RHEL-321604] {CVE-2026-139688}
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Sun Nov 29 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-15
- Source code updated from RHEL 9.9 errata kernel-5.14.0-741.28.1.el9_9
  - wifi: rtw88: fix OOB read from firmware RX descriptor exceeding DMA buffer (Filip Balluch) [RHEL-284238] {CVE-2026-74410}
  - wifi: rtw88: fix wrong pci_get_drvdata type in AER handlers (Filip Balluch) [RHEL-284238] {CVE-2026-74412}
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Thu Nov 12 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-14
- Source code from RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9
- Built against RHEL 9.9 GA kernel-5.14.0-741.20.1.el9_9

* Fri Oct 16 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-13.1
- Rebuilt against RHEL 9.8 GA kernel 5.14.0-687.58.1.el9_8

* Tue May 26 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-13
- Remove rtw88_8822bu driver since the latest is in the GA kernel
 
* Wed May 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-12
- Source code updated from RHEL 9.8 GA kernel
- Remove obsoleted patch
- Built against RHEL 9.8 GA kernel-5.14.0-687.5.3.el9_8

* Fri Jan 02 2026 Tuan Hoang <tqhoang@elrepo.org> - 0.0-11
- Fix problems in posttrans section

* Tue Nov 18 2025 Tuan Hoang <tqhoang@elrepo.org> - 0.0-10
- Rebuilt against RHEL 9.7 GA kernel
- Source code updated from 9.7 GA kernel
- Remove obsoleted patches
- Add support for more devices

* Sat Jul 19 2025 Tuan Hoang <tqhoang@elrepo.org> - 0.0-9
- Re-add rtw88_8822bu driver
- Add upstream patches for additional rtw88_8822bu devices

* Wed May 14 2025 Tuan Hoang <tqhoang@elrepo.org> - 0.0-8
- Rebuilt against RHEL 9.6 GA kernel
- Source code from kernel-5.14.0-570.12.1.el9_6

* Fri Apr 04 2025 Tuan Hoang <tqhoang@elrepo.org> - 0.0-7
- Revert: Fix incorrect module name in depmod conf file

* Wed Mar 26 2025 Tuan Hoang <tqhoang@elrepo.org> - 0.0-6
- Remove modules that are now included in RHEL 9.5 GA kernel
  - CONFIG_RTW88_USB
  - CONFIG_RTW88_8822BU
- Fix incorrect module name in depmod conf file

* Tue Nov 12 2024 Tuan Hoang <tqhoang@elrepo.org> - 0.0-5
- Rebuilt against RHEL 9.5 GA kernel
- Source code from kernel-5.14.0-503.11.1.el9_5

* Fri May 03 2024 Tuan Hoang <tqhoang@elrepo.org> - 0.0-4
- Rebuilt against 9.4 GA kernel 5.14.0-427.13.1.el9_4
- Source code from kernel-5.14.0-427.13.1.el9_4

* Sat Apr 20 2024 Tuan Hoang <tqhoang@elrepo.org> - 0.0-3
- Fix drivers missing from depmod conf file

* Sat Apr 20 2024 Tuan Hoang <tqhoang@elrepo.org> - 0.0-2
- Rebuilt against RHEL 9.3 errata kernel 5.14.0-362.18.1.el9_3

* Sat Apr 20 2024 Tuan Hoang <tqhoang@elrepo.org> - 0.0-1
- Initial build for EL9.3
- Built from the source for RHEL 9.3 GA kernel 
