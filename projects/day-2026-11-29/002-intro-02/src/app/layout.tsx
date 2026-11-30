import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 첫 자취방 소개 페이지",
  description: "첫 자취방의 인테리어와 생활 꿀팁을 소개하고, 꿀팁을 추가·수정·삭제할 수 있다. 방문자가 인테리어 사진에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
