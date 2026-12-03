import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "바다 날씨 정보",
  description: "바다 날씨와 파도·조류 정보를 제공하고, 해역 이름으로 날씨를 검색할 수 있다. 회원가입과 로그인으로 나만의 관측 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
