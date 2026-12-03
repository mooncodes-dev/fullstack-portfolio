import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "필라테스 소도구 기록 페이지",
  description: "필라테스 소도구 동작과 수업 기록을 관리하고, 소도구 이름으로 기록을 검색할 수 있다. 회원가입과 로그인으로 나만의 수업 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
