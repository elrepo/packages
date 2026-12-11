# Define the kmod package name here.
# Add the option '--with open' to build the kernel-open driver
%if %{?_with_open:1}%{!?_with_open:0}
%define kmod_open	-open
%endif

%define kmod_basename	nvidia
%define kmod_name	%{kmod_basename}%{?kmod_open}

# If kmod_kernel_version isn't defined on the rpmbuild line, define it here.
%{!?kmod_kernel_version: %define kmod_kernel_version 4.18.0-553.144.1.el8_10}

%{!?dist: %define dist .el8}

Name:		kmod-%{kmod_name}
Version:	595.112.13
Release:	1.1%{?dist}
Summary:	NVIDIA OpenGL kernel driver module
Group:		System Environment/Kernel
License:	MIT and Redistributable, no modification permitted
URL:		https://www.nvidia.com/

# Sources
Source0:	https://download.nvidia.com/XFree86/Linux-x86_64/%{version}/NVIDIA-Linux-x86_64-%{version}.run
Source1:	blacklist-nouveau.conf
Source2:	dracut-nvidia.conf
Source3:	modprobe-nvidia.conf

%if %{?_with_src:0}%{!?_with_src:1}
NoSource: 0
%endif

%define __spec_install_post /usr/lib/rpm/check-buildroot \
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

# ensure version of gcc matches that used to build the kernel
%if "%{kmod_kernel_version}" == "4.18.0-80.el8"
BuildRequires:	gcc = 8.2.1
%endif
%if "%{kmod_kernel_version}" == "4.18.0-147.el8"
BuildRequires:	gcc = 8.3.1
%endif
%if "%{kmod_kernel_version}" == "4.18.0-305.el8"
BuildRequires:	gcc = 8.4.1
%endif
%if "%{kmod_kernel_version}" >= "4.18.0-348.el8"
BuildRequires:	gcc = 8.5.0
%endif

Provides:	kernel-modules >= %{kmod_kernel_version}.%{_arch}
Provides:	kmod-%{kmod_basename} = %{?epoch:%{epoch}:}%{version}-%{release}

%if %{?_with_open:1}%{!?_with_open:0}
Conflicts:	kmod-%{kmod_basename}
%else
Conflicts:	kmod-%{kmod_basename}-open
%endif

Requires:	nvidia-x11-drv = %{?epoch:%{epoch}:}%{version}
Requires(post):	%{_sbindir}/weak-modules
Requires(postun):	%{_sbindir}/weak-modules
Requires:	kernel >= %{kmod_kernel_version}

%description
This package provides the NVIDIA OpenGL kernel%{?kmod_open} driver modules.
It is built to depend upon the specific ABI provided by a range of releases
of the same variant of the Linux kernel and not on any one specific build.

%prep
%setup -q -c -T
echo "override %{kmod_basename} * weak-updates/%{kmod_basename}" > kmod-%{kmod_name}.conf
echo "override %{kmod_basename}-drm * weak-updates/%{kmod_basename}" >> kmod-%{kmod_name}.conf
echo "override %{kmod_basename}-modeset * weak-updates/%{kmod_basename}" >> kmod-%{kmod_name}.conf
echo "override %{kmod_basename}-peermem * weak-updates/%{kmod_basename}" >> kmod-%{kmod_name}.conf
echo "override %{kmod_basename}-uvm * weak-updates/%{kmod_basename}" >> kmod-%{kmod_name}.conf
sh %{SOURCE0} --extract-only --target nvidiapkg
%{__cp} -a nvidiapkg _kmod_build_

%build
# export IGNORE_CC_MISMATCH=1
export SYSSRC=%{_usrsrc}/kernels/%{kmod_kernel_version}.%{_arch}
pushd _kmod_build_/kernel%{?kmod_open}
%{__make} %{?_smp_mflags} module
popd

whitelist="/lib/modules/kabi-current/kabi_whitelist_%{_target_cpu}"
for modules in $( find . -name "*.ko" -type f -printf "%{findpat}\n" | sed 's|\.ko$||' | sort -u ) ; do
	# update greylist
	nm -u ./$modules.ko | sed 's/.*U //' |  sed 's/^\.//' | sort -u | while read -r symbol; do
		grep -q "^\s*$symbol\$" $whitelist || echo "$symbol" >> ./greylist
	done
done
sort -u greylist | uniq > greylist.txt

%install
%{__install} -d %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
pushd _kmod_build_/kernel%{?kmod_open}
%{__install} %{kmod_basename}.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
%{__install} %{kmod_basename}-drm.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
%{__install} %{kmod_basename}-modeset.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
%{__install} %{kmod_basename}-peermem.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
%{__install} %{kmod_basename}-uvm.ko %{buildroot}/lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename}/
popd
pushd _kmod_build_
# Install GPU System Processor (GSP) firmware
%{__install} -d %{buildroot}/lib/firmware/nvidia/%{version}/
%{__install} -p -m 0755 firmware/gsp_ga10x.bin %{buildroot}/lib/firmware/nvidia/%{version}/gsp_ga10x.bin
%{__install} -p -m 0755 firmware/gsp_tu10x.bin %{buildroot}/lib/firmware/nvidia/%{version}/gsp_tu10x.bin
popd
%{__install} -d %{buildroot}%{_sysconfdir}/depmod.d/
%{__install} -m 0644 kmod-%{kmod_name}.conf %{buildroot}%{_sysconfdir}/depmod.d/
%{__install} -d %{buildroot}%{_prefix}/lib/modprobe.d/
%{__install} -m 0644 %{SOURCE1} %{buildroot}%{_prefix}/lib/modprobe.d/blacklist-nouveau.conf
%{__install} -d %{buildroot}%{_sysconfdir}/dracut.conf.d/
%{__install} -m 0644 %{SOURCE2} %{buildroot}%{_sysconfdir}/dracut.conf.d/dracut-nvidia.conf
%{__install} -d %{buildroot}%{_sysconfdir}/modprobe.d/
%{__install} -m 0644 %{SOURCE3} %{buildroot}%{_sysconfdir}/modprobe.d/modprobe-nvidia.conf
%{__install} -d %{buildroot}%{_defaultdocdir}/kmod-%{kmod_name}-%{version}/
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
# One user requires X11 with IndirectGLX (IGLX)
# With modeset=1, the X11 session crashes and goes back to GDM
# Need to check if IndirectGLX is configured and set modeset accordingly
HAS_INDIRECT_GLX=`grep IndirectGLX %{_sysconfdir}/X11/xorg.conf %{_sysconfdir}/X11/xorg.conf.d/*.conf 2>/dev/null`
if [ -n "${HAS_INDIRECT_GLX}" ]; then
	# Explicitly disable modeset for 595+ drivers since the default value is true
	sed -i 's/^options nvidia_drm modeset=1/options nvidia_drm modeset=0/g' %{_sysconfdir}/modprobe.d/modprobe-nvidia.conf

	# Fixes commented out modeset for previous 580 drivers
	sed -i 's/^#options nvidia_drm modeset=1/options nvidia_drm modeset=0/g' %{_sysconfdir}/modprobe.d/modprobe-nvidia.conf
else
	# Explicitly enables modeset for 595+ drivers
	sed -i 's/^options nvidia_drm modeset=0/options nvidia_drm modeset=1/g' %{_sysconfdir}/modprobe.d/modprobe-nvidia.conf

	# Fixes commented out modeset for previous 580 drivers
	sed -i 's/^#options nvidia_drm modeset=1/options nvidia_drm modeset=1/g' %{_sysconfdir}/modprobe.d/modprobe-nvidia.conf
fi

modules=( $(find /lib/modules/%{kmod_kernel_version}.%{_arch}/extra/%{kmod_basename} | grep '\.ko$') )
printf '%s\n' "${modules[@]}" | %{_sbindir}/weak-modules --add-modules --no-initramfs

mkdir -p "%{kver_state_dir}"
touch "%{kver_state_file}"

exit 0

%posttrans
# We have to re-implement part of weak-modules here because it doesn't allow
# calling initramfs regeneration separately
if [ -f "%{kver_state_file}" ]; then
#	kver_base="%{kmod_kernel_version}"
#	kvers=$(ls -d "/lib/modules/${kver_base%%%%-*}"*)
#
#	for k_dir in $kvers; do
#		k="${k_dir#/lib/modules/}"
#
#		tmp_initramfs="/boot/initramfs-$k.tmp"
#		dst_initramfs="/boot/initramfs-$k.img"
#
#		# The same check as in weak-modules: we assume that the kernel present
#		# if the symvers file exists.
#		if [ -e "$k_dir/symvers.gz" ]; then
#			/usr/bin/dracut -f "$tmp_initramfs" "$k" || exit 1
#			cmp -s "$tmp_initramfs" "$dst_initramfs"
#			if [ "$?" = 1 ]; then
#				mv "$tmp_initramfs" "$dst_initramfs"
#			else
#				rm -f "$tmp_initramfs"
#			fi
#		fi
#	done

	rm -f "%{kver_state_file}"
	rmdir "%{kver_state_dir}" 2> /dev/null
fi

rmdir "%{dup_state_dir}" 2> /dev/null

# Update initramfs for all kABI compatible kernels
if [ -x /usr/bin/dracut ]; then
	# get installed kernels
	for KERNEL in $(rpm -q --qf '%{v}-%{r}.%{arch}\n' kernel); do
		VMLINUZ="/boot/vmlinuz-"$KERNEL
		# Check kABI compatibility
		for KABI in $(find /lib/modules -name nvidia.ko | cut -d / -f 4); do
			if [[ "$KERNEL" == "$KABI" && -e "$VMLINUZ" ]]; then
				/usr/bin/dracut --add-drivers nvidia -f /boot/initramfs-$KERNEL.img $KERNEL
			fi
		done
	done
fi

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
%license nvidiapkg/LICENSE
/lib/modules/%{kmod_kernel_version}.%{_arch}/
%config %{_sysconfdir}/depmod.d/kmod-%{kmod_name}.conf
%config %{_sysconfdir}/dracut.conf.d/dracut-nvidia.conf
%config(noreplace) %{_sysconfdir}/modprobe.d/modprobe-nvidia.conf
%config %{_prefix}/lib/modprobe.d/blacklist-nouveau.conf
%doc %{_defaultdocdir}/kmod-%{kmod_name}-%{version}/
%dir /lib/firmware/nvidia/%{version}/
/lib/firmware/nvidia/%{version}/*.bin

%changelog
* Thu Dec 10 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.112.13-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Thu Dec 10 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.112.13-1
- Updated to version 595.112.13
- Fixes CVE-2026-65152
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10

* Fri Oct 23 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.112.07-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Fri Oct 23 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.112.07-1
- Fixed IndirectGLX modeset workaround
- Updated to version 595.112.07
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10

* Sun Sep 27 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.104.02-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Sun Sep 27 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.104.02-1
- Updated to version 595.104.02
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10

* Thu Aug 27 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.99.02-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Thu Aug 27 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.99.02-1
- Updated to version 595.99.02
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10

* Mon Aug 03 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.91.07-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Mon Aug 03 2026 Tuan Hoang <tqhoang@elrepo.org> - 595.91.07-1
- Updated to version 595.91.07
- Built against RHEL 8.10 GA kernel-4.18.0-553.el8_10

* Thu Jul 16 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.159.04-1.2
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.144.1.el8_10

* Wed May 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.159.04-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Wed May 20 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.159.04-1
- Updated to version 580.159.04
- Built against RHEL 8.10 GA kernel

* Tue Apr 28 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.159.03-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Tue Apr 28 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.159.03-1
- Updated to version 580.159.03
- Built against RHEL 8.10 GA kernel

* Sun Mar 15 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.142-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Sun Mar 15 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.142-1
- Updated to version 580.142
- Built against RHEL 8.10 GA kernel

* Thu Jan 15 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.126.09-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Thu Jan 15 2026 Tuan Hoang <tqhoang@elrepo.org> - 580.126.09-1
- Updated to version 580.126.09
- Built against RHEL 8.10 GA kernel

* Fri Dec 12 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.119.02-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Fri Dec 12 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.119.02-1
- Updated to version 580.119.02
- Built against RHEL 8.10 GA kernel

* Fri Nov 07 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.105.08-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Fri Nov 07 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.105.08-1
- Updated to version 580.105.08
- Built against RHEL 8.10 GA kernel

* Thu Oct 02 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.95.05-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Thu Oct 02 2025 Tuan Hoang <tqhoang@elrepo.org> - 580.95.05-1
- Updated to version 580.95.05
- Built against RHEL 8.10 GA kernel

* Thu Oct 02 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.195.03-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Thu Oct 02 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.195.03-1
- Updated to version 570.195.03
- Built against RHEL 8.10 GA kernel

* Thu Sep 18 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.190-1.1
- Rebuilt against RHEL 8.10 errata kernel 4.18.0-553.75.1.el8_10

* Thu Sep 11 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.190-1
- Updated to version 570.190

* Wed Sep 03 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.181-2
- Add workaround to prevent X11 crash with IndirectGLX

* Thu Aug 21 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.181-1
- Updated to version 570.181
- Add modprobe-nvidia.conf

* Fri Jul 18 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.172.08-1
- Updated to version 570.172.08

* Thu Jun 19 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.169-1
- Updated to version 570.169

* Tue May 20 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.153.02-1
- Updated to version 570.153.02

* Sat Apr 26 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.144-1
- Updated to version 570.144

* Sun Apr 06 2025 Tuan Hoang <tqhoang@elrepo.org> - 570.133.07-1
- Updated to version 570.133.07
- Add option to build kernel-open driver
- Add LICENSE file

* Tue Jan 28 2025 Tuan Hoang <tqhoang@elrepo.org> - 550.144.03-1
- Updated to version 550.144.03

* Thu Dec 26 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.142-1
- Updated to version 550.142

* Tue Nov 19 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.135-1
- Updated to version 550.135

* Tue Oct 22 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.127.05-1
- Updated to version 550.127.05

* Sat Oct 05 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.120-1
- Updated to version 550.120

* Thu Aug 01 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.107.02-1
- Updated to version 550.107.02

* Tue Jul 09 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.100-1
- Updated to version 550.100

* Wed Jun 05 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.90.07-1
- Updated to version 550.90.07

* Fri May 24 2024 Tuan Hoang <tqhoang@elrepo.org> - 550.78-1
- Rebuilt against RHEL 8.10 GA kernel 4.18.0-553.el8_10
- Updated to version 550.78

* Thu Apr 18 2024 Philip J Perry <phil@elrepo.org> - 550.76-1
- Updated to version 550.76

* Sat Mar 23 2024 Philip J Perry <phil@elrepo.org> - 550.67-1
- Updated to version 550.67

* Sun Feb 25 2024 Philip J Perry <phil@elrepo.org> - 550.54.14-1
- Updated to version 550.54.14

* Wed Jan 17 2024 Tuan Hoang <tqhoang@elrepo.org> - 535.154.05-1
- Updated to version 535.154.05
- Fix missing peermem and uvm lines from depmod conf file

* Tue Nov 14 2023 Philip J Perry <phil@elrepo.org> - 535.129.03-2
- Rebuilt for RHEL 8.9

* Wed Nov 08 2023 Philip J Perry <phil@elrepo.org> - 535.129.03-1
- Updated to version 535.129.03

* Mon Sep 25 2023 Philip J Perry <phil@elrepo.org> - 535.113.01-1
- Updated to version 535.113.01

* Wed Aug 23 2023 Philip J Perry <phil@elrepo.org> - 535.104.05-1
- Updated to version 535.104.05

* Wed Aug 09 2023 Philip J Perry <phil@elrepo.org> - 535.98-1
- Updated to version 535.98

* Thu Jul 20 2023 Philip J Perry <phil@elrepo.org> - 535.86.05-1
- Updated to version 535.86.05

* Sun Jun 25 2023 Philip J Perry <phil@elrepo.org> - 535.54.03-1
- Updated to version 535.54.03

* Tue May 16 2023 Philip J Perry <phil@elrepo.org> 525.116.04-2
- Rebuilt for RHEL 8.8

* Wed May 10 2023 Philip J Perry <phil@elrepo.org> - 525.116.04-1
- Updated to version 525.116.04

* Wed Apr 26 2023 Philip J Perry <phil@elrepo.org> - 525.116.03-1
- Updated to version 525.116.03

* Fri Mar 31 2023 Philip J Perry <phil@elrepo.org> - 525.105.17-1
- Updated to version 525.105.17

* Thu Mar 30 2023 Philip J Perry <phil@elrepo.org> - 525.89.02-1
- Updated to version 525.89.02

* Sat Jan 21 2023 Philip J Perry <phil@elrepo.org> - 525.85.05-1
- Updated to version 525.85.05

* Sun Jan 15 2023 Philip J Perry <phil@elrepo.org> 525.78.01-2
- Rebuilt against kernel-4.18.0-425.10.1.el8_7 due to a bug in the RHEL kernel
  [https://access.redhat.com/solutions/6985596]

* Fri Jan 06 2023 Philip J Perry <phil@elrepo.org> - 525.78.01-1
- Updated to version 525.78.01

* Tue Nov 29 2022 Philip J Perry <phil@elrepo.org> - 525.60.11-1
- Updated to version 525.60.11

* Sun Nov 27 2022 Philip J Perry <phil@elrepo.org> - 515.86.01-1
- Updated to version 515.86.01

* Tue Nov 08 2022 Philip J Perry <phil@elrepo.org> - 515.76-2
- Rebuilt for RHEL 8.7

* Sat Sep 24 2022 Philip J Perry <phil@elrepo.org> - 515.76-1
- Updated to version 515.76

* Sun Aug 07 2022 Philip J Perry <phil@elrepo.org> - 515.65.01-1
- Updated to version 515.65.01

* Wed Jun 29 2022 Philip J Perry <phil@elrepo.org> - 515.57-1
- Updated to version 515.57

* Mon Jun 27 2022 Philip J Perry <phil@elrepo.org> - 515.48.07-1
- Updated to version 515.48.07

* Mon May 23 2022 Philip J Perry <phil@elrepo.org> - 470.129.06-1
- Updated to version 470.129.06

* Tue May 10 2022 Philip J Perry <phil@elrepo.org> - 470.103.01-2
- Rebuilt for RHEL 8.6

* Tue Feb 01 2022 Philip J Perry <phil@elrepo.org> - 470.103.01-1
- Updated to version 470.103.01

* Tue Dec 14 2021 Philip J Perry <phil@elrepo.org> - 470.94-1
- Updated to version 470.94

* Thu Nov 11 2021 Philip J Perry <phil@elrepo.org> - 470.86-1
- Updated to version 470.86
- Fix modes on source files

* Wed Nov 10 2021 Philip J Perry <phil@elrepo.org> - 470.82.00-2
- Rebuilt for RHEL8.5
- Fix SB-signing issue caused by /usr/lib/rpm/brp-strip
  [https://bugzilla.redhat.com/show_bug.cgi?id=1967291]
- Update stripping of modules

* Thu Oct 28 2021 Philip J Perry <phil@elrepo.org> - 470.82.00-1
- Updated to version 470.82.00

* Tue Sep 21 2021 Philip J Perry <phil@elrepo.org> - 470.74-1
- Updated to version 470.74
- Removed conflict with centos-stream-release
  [https://elrepo.org/bugs/view.php?id=1139]

* Wed Aug 11 2021 Philip J Perry <phil@elrepo.org> - 470.63.01-1
- Updated to version 470.63.01
- Add firmware for nvidia.ko module

* Mon Jul 19 2021 Philip J Perry <phil@elrepo.org> - 470.57.02-1
- Updated to version 470.57.02
- Adds nvidia-peermem kernel module
