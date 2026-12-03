import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "모션그래픽 디자이너 포트폴리오",
  description: "모션그래픽 작업물과 스토리보드를 소개하고, 작업물 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 작업물을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
