import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "정원 조경 디자이너 포트폴리오",
  description: "조경 설계 작업물과 정원 사진을 소개하고, 정원 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 작업을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
