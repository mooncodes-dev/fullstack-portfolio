import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "자외선 지수 정보 사이트",
  description: "자외선 지수와 피부 보호 팁을 알려주고, 지수별로 정보를 검색할 수 있다. 회원가입과 로그인으로 나만의 관측 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
