import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "조경 디자인 포트폴리오",
  description: "설계한 정원과 조경 사진을 올리고, 프로젝트 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 프로젝트를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
