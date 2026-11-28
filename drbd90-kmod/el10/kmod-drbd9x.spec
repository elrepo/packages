# Define the kmod package name here.
%define kmod_name		drbd9x
%define real_name 		drbd

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 6.12.0-264.14.1.el10_3}

%{!?dist: %define dist .el10}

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
		/usr/lib/rpm/brp-strip-static-archive /usr/bin/strip

%define findpat %( echo "%""P" )
%define __find_requires /usr/lib/rpm/redhat/find-requires.ksyms
%define __find_provides /usr/lib/rpm/redhat/find-provides.ksyms %{kmod_name} %{?epoch:%{epoch}:}%{version}-%{release}
%define dup_state_dir %{_localstatedir}/lib/rpm-state/kmod-dups
%define kver_state_dir %{dup_state_dir}/kver
%define kver_state_file %{kver_state_dir}/%{kmod_kernel_version}.%{_arch}
%define dup_module_list %{dup_state_dir}/rpm-kmod-%{kmod_name}-modules
%define debug_package %{nil}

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
		if [ -e "/$k_dir/symvers.xz" ]; then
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
* Tue Nov 24 2026 Akemi Yagi <toracat@elrepo.org> -9.3.5-1.el10_3
- Version updated to 9.3.5

* Wed Nov 11 2026 Akemi Yagi <toracat@elrepo.org> -9.3.4-2.el10_3
- Rebuilt against the RHEL 10.3 GA kernel. kernel-6.12.0-264.14.1.el10_3

* Wed Sep 16 2026 Akemi Yagi <toracat@elrepo.org> -9.3.4-1.el10_2
- Version updated to 9.3.4

* Thu Jul 16 2026 Akemi Yagi <toracat@elrepo.org> -9.3.3-1.el10_2
- Version updated to 9.3.3

* Tue May 19 2026 Akemi Yagi <toracat@elrepo.org> -9.3.2-2.el10_2
- Rebuilt against the RHEL 10.2 GA kernel. kernel-6.12.0-211.7.3.el10_2

* Fri Apr 24 2026 Akemi Yagi <toracat@elrepo.org> -9.3.2-1.el10_1
- Version updated to 9.3.2

* Sat Mar 14 2026 Akemi Yagi <toracat@elrepo.org> -9.3.1-1.el10_1
- Version updated to 9.3.1

* Thu Jan 08 2026 Tuan Hoang <tqhoang@elrepo.org> - 9.3.0-1.el10_1
- Version updated to 9.3.0
- Add 'override drbd_transport_lb-tcp' to kmod-drbd9x.conf
- Add 'override drbd_transport_rdma' to kmod-drbd9x.conf
- Add conflicts with drbd84
- Fix posttrans bugs
  - Fix broken kvers (suffix removal requires four percent symbols)
  - Improve kvers usage (suffix changed from dot to hyphen)
  - Fix incorrect symvers filename
- Fix hard-coded arch in post section

* Sun Nov 30 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.16-1.el10_1
- version updated to 9.2.16

* Fri Nov 14 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.15-3.el10_1
- Rebuilt for RHEL 10.1
  against GA kernel 6.12.0-124.8.1.el10_1

* Mon Sep 29 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.15-2.el10_0
- Rebuilt against kernel 6.12.0-55.34.1.el10_0

* Sat Sep 27 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.15-1.el10_0
- version updated to 9.2.15

* Sat Jun 07 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.14-1.el10_0
- version updated to 9.2.14

* Mon May 19 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-2.el10_0
- Rebuilt against the RHEL 10 GA kernel 6.12.0-55.9.1.el10_0

* Thu Mar 27 2025 Akemi Yagi <toracat@elrepo.org> - 9.2.13-1.el10
- Version updated to 9.2.13

* Tue Mar 18 2025 Akemi Yagi <toracat@elrepo.org> - 9.1.23-2.el10
- Rebuilt for RHEL 10 beta kernel 6.12.0-55.6.1.el10_0

* Wed Dec 18 2024 Akemi Yagi <toracat@elrepo.org> - 9.1.23-1.el10
- Initial build for RHEL 10 beta
