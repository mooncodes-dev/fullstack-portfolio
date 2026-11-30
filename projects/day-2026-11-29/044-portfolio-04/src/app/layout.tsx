import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "조명 디자이너 포트폴리오",
  description: "디자인한 조명과 공간 연출을 소개하고, 회원가입과 로그인으로 나만의 조명 사례를 관리할 수 있다. 조명 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
