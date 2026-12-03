import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 유리공예 도전 소개 페이지",
  description: "유리공예 도전 과정과 유리 작품을 소개하고, 유리 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 작품을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
