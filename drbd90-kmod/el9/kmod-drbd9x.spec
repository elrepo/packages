# Define the kmod package name here.
%define kmod_name		drbd9x
%define real_name 		drbd

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 5.14.0-741.20.1.el9_9}

%{!?dist: %define dist .el9}

Name:		kmod-%{kmod_name}
Version:	9.3.5
Release:	1%{?dist}
Summary:	%{kmod_name} kernel module(s)
Group:		System Environment/Kernel
License:	GPLv2
URL:		http://www.drbd.org/

Conflicts:	kmod-drbd84

# Sources
Source0:	%{real_name}-%{version}.tar.gz
Source5:	GPL-v2.0.txt

# Source code patches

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

BuildRoot:	%(mktemp -ud %{_tmppath}/%{name}-%{version}-%{release}-XXXXXX)

ExclusiveArch:	x86_64

BuildRequires:	elfutils-libelf-devel
BuildRequires:	kernel-devel = %{kmod_kernel_version}
BuildRequires:	kernel-abi-stablelists
BuildRequires:	kernel-rpm-macros
BuildRequires:	redhat-rpm-config
BuildRequires:  rpm-build
BuildRequires:  gcc
BuildRequires:  make

Provides:	kernel-modules >= %{kmod_kernel_version}.%{_arch}
Provides:	kmod-%{kmod_name} = %{?epoch:%{epoch}:}%{version}-%{release}

Requires(post):		%{_sbindir}/depmod
Requires(postun): 	%{_sbindir}/depmod
Requires(post):		%{_sbindir}/weak-modules
Requires(postun):	%{_sbindir}/weak-modules
Requires:		kernel >= %{kmod_kernel_version}
Requires:		kernel-core-uname-r >= %{kmod_kernel_version}

%description
DRBD is a distributed replicated block device. It mirrors a
block device over the network to another machine. Think of it
as networked raid 1. It is a building block for setting up
high availability (HA) clusters.
This package provides the %{kmod_name} kernel module(s).
It is built to depend upon the specific ABI provided by a range of releases
of the same variant of the Linux kernel and not on any one specific build.

%prep
%setup -n %{real_name}-%{version}

echo "override %{real_name} * weak-updates/%{kmod_name}" > kmod-%{kmod_name}.conf
echo "override drbd_transport_lb-tcp * weak-updates/%{kmod_name}" >> kmod-%{kmod_name}.conf
echo "override drbd_transport_rdma * weak-updates/%{kmod_name}" >> kmod-%{kmod_name}.conf
echo "override drbd_transport_tcp * weak-updates/%{kmod_name}" >> kmod-%{kmod_name}.conf

%build
%{__make} %{?_smp_mflags} module KDIR=%{kernel_source}  KVER=%{kversion}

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
%{__install} drbd/build-current/*.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_name}/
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
* Tue Nov 24 2026 Akemi Yagi <toracat@elrepo.org> -9.3.5-1.el9_9
- Version updated to 9.3.5

* Wed Nov 11 2026 Akemi Yagi <toracat@elrepo.org> -9.3.4-2.el9_9
- Rebuilt against the RHEL 9.9 GA kernel 5.14.0-741.20.1.el9_9

* Wed Sep 16 2026 Akemi Yagi <toracat@elrepo.org> -9.3.4-1.el9_8
- Version updated to 9.3.4

* Thu Jul 16 2026 Akemi Yagi <toracat@elrepo.org> -9.3.3-1.el9_8
- Version updated to 9.3.3

* Tue May 19 2026 Akemi Yagi <toracat@elrepo.org> -9.3.2-2.el9_8
- Rebuilt against the RHEL 9.8 GA kernel. kernel-5.14.0-687.5.3.el9_8

* Fri Apr 24 2026 Akemi Yagi <toracat@elrepo.org> -9.3.2-1.el9_7
- Version updated to 9.3.2

* Sat Mar 14 2026 Akemi Yagi <toracat@elrepo.org> -9.3.1-1.el9_7
- Version updated to 9.3.1

* Thu Jan 08 2026 Tuan Hoang <tqhoang@elrepo.org> - 9.3.0-1.el9_7
- Version updated to 9.3.0
- Add 'override drbd_transport_lb-tcp' to kmod-drbd9x.conf
- Add 'override drbd_transport_rdma' to kmod-drbd9x.conf
- Add conflicts with drbd84
- Fix problems in posttrans section
- Fix macro usage in files section
- Fix hard-coded arch in post section

* Sun Nov 30 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.16-1.el9_7
- version updated to 9.2.16

* Thu Nov 13 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.14-2.el9_7
- Rebuilt for RHEL 9.7 
  against GA kernel 5.14.0-611.5.1.el9_7

* Sat Jun 07 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.14-1.el9_6
- verison updated to 9.2.14

* Tue May 13 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-4.el9_6
- Built for RHEL 9.6

* Mon Mar 31 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-3.el9_5
- Correct kmod-drbd9x.conf

* Mon Mar 31 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-2.el9_5
- 'override drbd_transport_tcp' added to kmod-drbd9x.conf

* Thu Mar 27 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-1.el9_5
- Updated to 9.2.13

* Mon Nov 18 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.12-1.el9_5
- Updated to 9.2.12
- Built for RHEL 9.5

* Mon Aug 12 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.11-1.el9_4
- Updated to 9.2.11

* Fri Jun 28 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.10-1.el9_4
- Updated to 9.2.10

* Thu May 02 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.8-1.el9_4
- Updated to 9.2.8
- Built for RHEL 9.4

* Wed Feb 07 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.5-3.el9_3
- Rebuilt against kernel-5.14.0-362.18.1.el9_3

* Wed Feb 07 2024 Akemi Yagi <toracat@elrepo.org> - 9.2.5-2.el9_3
- Built against el9.3 GA kernel 5.14.0-362.8.1.el9_3

* Sat Aug 12 2023 Akemi Yagi <toracat@elrepo.org> - 9.2.5-1.el9_2
- Updated to 9.2.5
- Built against kernel-5.14.0-284.11.1.el9_2

* Tue Apr 11 2023 Akemi Yagi <toracat@elrepo.org> - 9.2.3-1.el9_1
- Updated to 9.2.3

* Wed Feb 01 2023 Akemi Yagi <toracat@elrepo.org> - 9.2.2-1.el9_1
- Updated to 9.2.2

* Mon Nov 21 2022 Akemi Yagi <toracat@elrepo.org> - 9.2.1.el9_1
- Upgraded to 9.2.1
- Built against RHEL 9.1 GA kernel

* Mon Nov 14 2022 Akemi Yagi <toracat@elrepo.org> - 9.1.12.el9_1
- Updated to 9.1.12
- Rebuilt against RHEL 9.1 GA kernel 5.14.0-162.6.1.el9_1

* Thu Oct 13 2022 Akemi Yagi <toracat@elrepo.org> - 9.1.11-1.el9
- Updated to 9.1.11
- version 9.1.8 had an issue and has been removed.

* Wed Jul 27 2022 Akemi Yagi <toracat@elrepo.org> - 9.1.8-1.el9
- Updated to 9.1.8
- Build errors on RHEL 9 have been fixed in the code

* Tue May 24 2022 Akemi Yagi <toracat@elrepo.org> - 9.1.7-1.el9
- Renamed from drbd90 to drbd9x
- Initial build for RHEL 9
- Built against RHEL 9.0 GA kernel 5.14.0-70.13.1.el9_0
- Updated to 9.1.7
- Fix build errors on RHEL 9
  [https://github.com/LINBIT/drbd/issues/38]

* Sat Dec 18 2021 Akemi Yagi <toracat@elrepo.org> - 9.1.5-1.el8_5
- Updated to 9.1.5

* Tue Nov 09 2021 Akemi Yagi <toracat@elrepo.org> - 9.1.4-2.el8_5
- Rebuilt against RHEL 8.5 GA kernel 4.18.0-348.el8

* Wed Oct 06 2021 Akemi Yagi <toracat@elrepo.org> - 9.1.4-1.el8_4
- Updated to 9.1.4

* Mon Sep 27 2021 Akemi Yagi <toracat@elrepo.org> - 9.0.30-1.el8_4
- Updated to 9.0.30

* Thu Jun 03 2021 Akemi Yagi <toracat@elrepo.org> - 9.0.29-1.el8_4
- Updated to 9.0.29
- Fix SB-signing issue caused by /usr/lib/rpm/brp-strip
  [https://bugzilla.redhat.com/show_bug.cgi?id=1967291]

* Wed May 26 2021 Akemi Yagi <toracat@elrepo.org> - 9.0.25-3.el8_4
- Rebuilt against RHEL 8.4 kernel
- Fix updating of initramfs image
  [https://elrepo.org/bugs/view.php?id=1060]

* Sat Nov 07 2020 Akemi Yagi <toracat@elrepo.org> - 9.0.25-2.el8_3
- Updated to 9.0.25
- Rebuilt against RHEL 8.3 kernel

* Tue Jun 23 2020 Akemi Yagi <toracat@elrepo.org> - 9.0.23-1.el8_2
- Updated to 9.0.23

* Tue Jun 23 2020 Akemi Yagi <toracat@elrepo.org> - 9.0.21-4.el8_2
- Rebuilt against kernel-4.18.0-193.6.3.el8_2

* Fri May 01 2020 Akemi Yagi <toracat@elrepo.org> - 9.0.21-3.el8_2
- Rebuilt against RHEL 8.2 kernel

* Sun Nov 24 2019 Akemi Yagi <toracat@elrepo.org> - 9.0.21-2.el8_1
- Updated to 9.0.21

* Fri Nov 22 2019 Akemi Yagi <toracat@elrepo.org> - 9.0.20-3.el8_1
- Rebuilt against RHEL 8.1 kernel

* Wed Nov 06 2019 Akemi Yagi <toracat@elrepo.org> - 9.0.20-2.el8_0
- Initial el8 build of the kmod package.
  [https://elrepo.org/bugs/view.php?id=965]
